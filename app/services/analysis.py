"""Análise de sentimento e assunto de cada conversa (roda em segundo plano)."""
import logging
from app.db import repository
from app.services.llm import chat_json

log = logging.getLogger(__name__)

SYSTEM = """Você analisa conversas de atendimento universitário.
Responda APENAS com JSON: {"assunto": "...", "sentimento": "..."}
- assunto: matricula | financeiro | disciplinas | outro
- sentimento (do ALUNO, ao final da conversa): positivo | neutro | negativo | muito_negativo
Use muito_negativo apenas para raiva, ameaça de desistência ou reclamação grave."""


def analyze_conversation(conversation_id: str) -> None:
    try:
        msgs = repository.get_messages(conversation_id)
        transcript = "\n".join(f"{m['role']}: {m['content']}" for m in msgs)
        result = chat_json(SYSTEM, [{"role": "user", "content": transcript}], temperature=0)
        assunto = result.get("assunto", "outro")
        sentimento = result.get("sentimento", "neutro")
        repository.update_conversation(conversation_id, assunto=assunto, sentimento=sentimento)

        if sentimento == "muito_negativo":
            repository.create_escalation(conversation_id, "humano", "Sentimento muito negativo detectado")
    except Exception as exc:  # nunca derrubar a API por causa da análise
        log.warning("Falha na análise da conversa %s: %s", conversation_id, exc)
