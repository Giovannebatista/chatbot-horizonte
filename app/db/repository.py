"""Acesso ao banco. Toda a escrita/leitura do Supabase passa por aqui."""
from datetime import datetime, timezone
from app.db.supabase import get_client


def create_conversation() -> str:
    res = get_client().table("conversations").insert({}).execute()
    return res.data[0]["id"]


def conversation_exists(conversation_id: str) -> bool:
    res = (get_client().table("conversations").select("id")
           .eq("id", conversation_id).limit(1).execute())
    return bool(res.data)


def add_message(conversation_id: str, role: str, content: str, agent: str | None = None) -> None:
    get_client().table("messages").insert({
        "conversation_id": conversation_id,
        "role": role,
        "content": content,
        "agent": agent,
    }).execute()
    get_client().table("conversations").update(
        {"ended_at": datetime.now(timezone.utc).isoformat()}
    ).eq("id", conversation_id).execute()


def get_history(conversation_id: str, limit: int = 10) -> list[dict]:
    """Últimas `limit` mensagens em ordem cronológica, no formato do LLM."""
    res = (get_client().table("messages").select("role, content")
           .eq("conversation_id", conversation_id)
           .order("created_at", desc=True).limit(limit).execute())
    return list(reversed(res.data))


def get_messages(conversation_id: str) -> list[dict]:
    res = (get_client().table("messages").select("role, content, agent, created_at")
           .eq("conversation_id", conversation_id).order("created_at").execute())
    return res.data


def update_conversation(conversation_id: str, **fields) -> None:
    get_client().table("conversations").update(fields).eq("id", conversation_id).execute()


def has_escalation(conversation_id: str, tipo: str) -> bool:
    res = (get_client().table("escalations").select("id")
           .eq("conversation_id", conversation_id).eq("tipo", tipo).limit(1).execute())
    return bool(res.data)


def create_escalation(conversation_id: str, tipo: str, motivo: str) -> bool:
    """Registra um encaminhamento. Retorna False se foi ignorado por duplicidade.

    tipo: 'humano' | 'sem_resposta' | 'erro_tecnico'
    - 'humano' é registrado uma vez por conversa (evita vários chamados iguais).
    - 'sem_resposta' e 'erro_tecnico' são eventos: cada ocorrência é registrada.
    - 'erro_tecnico' NÃO marca a conversa como escalada (não é atendimento).
    """
    if tipo == "humano" and has_escalation(conversation_id, "humano"):
        return False
    get_client().table("escalations").insert(
        {"conversation_id": conversation_id, "tipo": tipo, "motivo": motivo}
    ).execute()
    if tipo != "erro_tecnico":
        update_conversation(conversation_id, escalated=True)
    return True


def get_knowledge(especialista: str) -> list[dict]:
    res = (get_client().table("knowledge_base")
           .select("categoria, pergunta, resposta")
           .eq("especialista", especialista).eq("ativo", True).execute())
    return res.data


# ---- Dashboard (leituras agregadas; o Supabase limita a 1000 linhas por consulta) ----
def get_conversations_since(since_iso: str) -> list[dict]:
    res = (get_client().table("conversations")
           .select("id, started_at, assunto, sentimento, escalated")
           .gte("started_at", since_iso).order("started_at", desc=True).limit(1000).execute())
    return res.data


def get_escalations_since(since_iso: str) -> list[dict]:
    res = (get_client().table("escalations")
           .select("conversation_id, tipo, motivo, created_at")
           .gte("created_at", since_iso).order("created_at", desc=True).limit(1000).execute())
    return res.data


def count_messages_since(since_iso: str) -> int:
    res = (get_client().table("messages").select("id", count="exact")
           .gte("created_at", since_iso).limit(1).execute())
    return res.count or 0
