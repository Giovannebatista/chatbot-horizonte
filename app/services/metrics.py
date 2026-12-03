"""Agregação das métricas do dashboard (função pura, fácil de testar)."""
import re
from collections import Counter
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Fortaleza")  # mesmo fuso de Natal/RN
SENTIMENTOS = ["positivo", "neutro", "negativo", "muito_negativo"]
_LACUNA = re.compile(r"^Sem resposta na base \((\w+)\): (.*)$", re.S)


def _local(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(TZ)


def period_start(days: int) -> str:
    """Início (UTC, ISO) do primeiro dia do período, à meia-noite no fuso local."""
    first = datetime.now(TZ).date() - timedelta(days=days - 1)
    return datetime.combine(first, time.min, tzinfo=TZ).astimezone(timezone.utc).isoformat()


def build_metrics(conversations: list[dict], escalations: list[dict],
                  total_messages: int, days: int, today=None) -> dict:
    today = today or datetime.now(TZ).date()
    chave = [(today - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]
    por_dia = {d: {"dia": d, "total": 0, **{s: 0 for s in SENTIMENTOS}, "sem_analise": 0} for d in chave}
    assuntos, sentimentos = Counter(), Counter()

    for c in conversations:
        sent = c.get("sentimento") if c.get("sentimento") in SENTIMENTOS else "sem_analise"
        assuntos[c.get("assunto") or "sem_analise"] += 1
        sentimentos[sent] += 1
        row = por_dia.get(_local(c["started_at"]).date().isoformat())
        if row:
            row["total"] += 1
            row[sent] += 1

    tipos = Counter(e["tipo"] for e in escalations)
    lacunas = []
    for e in sorted(escalations, key=lambda e: e["created_at"], reverse=True):
        if e["tipo"] != "sem_resposta":
            continue
        m = _LACUNA.match(e["motivo"] or "")
        if m:  # registros antigos não guardavam a pergunta
            lacunas.append({"quando": e["created_at"], "especialista": m.group(1), "pergunta": m.group(2)})

    recentes = [
        {k: c.get(k) for k in ("id", "started_at", "assunto", "sentimento", "escalated")}
        for c in sorted(conversations, key=lambda c: c["started_at"], reverse=True)[:10]
    ]
    return {
        "periodo_dias": days,
        "totais": {"conversas": len(conversations), "mensagens": total_messages,
                   "humano": tipos["humano"], "sem_resposta": tipos["sem_resposta"],
                   "erro_tecnico": tipos["erro_tecnico"]},
        "por_dia": list(por_dia.values()),
        "assuntos": dict(assuntos),
        "sentimentos": dict(sentimentos),
        "lacunas": lacunas[:10],
        "recentes": recentes,
    }
