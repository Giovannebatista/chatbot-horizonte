import logging
import os
from pathlib import Path
from uuid import UUID

from fastapi import BackgroundTasks, FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import auth
from app.agents import generalista
from app.agents.base import HANDOFF_HUMANO, HANDOFF_SEM_RESPOSTA
from app.config import get_settings
from app.db import repository
from app.services import metrics
from app.services.analysis import analyze_conversation

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Chatbot Instituto Horizonte", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # restringir ao domínio do frontend em produção
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth.router)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: UUID | None = None


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    agent: str
    escalated: bool           # True quando o aluno foi encaminhado (humano ou sem resposta)
    handoff: str | None = None  # humano | sem_resposta | erro_tecnico | None


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest, background: BackgroundTasks):
    limit = get_settings().history_limit

    if req.conversation_id:
        conv_id = str(req.conversation_id)
        if not repository.conversation_exists(conv_id):
            raise HTTPException(404, "Conversa não encontrada")
    else:
        conv_id = repository.create_conversation()

    repository.add_message(conv_id, "user", req.message.strip())
    history = repository.get_history(conv_id, limit)

    reply = generalista.handle(history)

    if reply.handoff:
        repository.create_escalation(conv_id, reply.handoff, reply.reason or reply.handoff)
    escalated = reply.handoff in (HANDOFF_HUMANO, HANDOFF_SEM_RESPOSTA)

    repository.add_message(conv_id, "assistant", reply.text, reply.agent)
    if os.getenv("VERCEL"):
        analyze_conversation(conv_id)
    else:
        background.add_task(analyze_conversation, conv_id)

    return ChatResponse(conversation_id=conv_id, reply=reply.text, agent=reply.agent,
                        escalated=escalated, handoff=reply.handoff)


@app.get("/conversations/{conversation_id}/messages")
def messages(conversation_id: UUID):
    conv_id = str(conversation_id)
    if not repository.conversation_exists(conv_id):
        raise HTTPException(404, "Conversa não encontrada")
    return repository.get_messages(conv_id)


@app.get("/dashboard/metrics")
def dashboard_metrics(days: int = Query(30, ge=1, le=90), _: str = Depends(auth.require_manager)):
    start = metrics.period_start(days)
    return metrics.build_metrics(
        repository.get_conversations_since(start),
        repository.get_escalations_since(start),
        repository.count_messages_since(start),
        days,
    )


# Chat web: servido pela própria API em http://localhost:8000/ (deve ser o último registro de rota)
# Páginas em public/. Local e Docker: a API serve a pasta.
# Na Vercel, a plataforma serve public/ pela CDN
PUBLIC_DIR = Path(__file__).resolve().parent.parent / "public"
if PUBLIC_DIR.exists() and not os.getenv("VERCEL"):
    app.mount("/", StaticFiles(directory=PUBLIC_DIR, html=True), name="public")