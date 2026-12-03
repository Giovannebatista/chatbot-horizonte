from datetime import date

from app.services.metrics import build_metrics

HOJE = date(2026, 11, 26)


def conv(id, ts, assunto, sentimento, escalated=False):
    return {"id": id, "started_at": ts, "assunto": assunto, "sentimento": sentimento, "escalated": escalated}


def test_agregacao_basica():
    convs = [
        conv("a", "2026-11-26T15:00:00+00:00", "matricula", "neutro"),
        conv("b", "2026-11-26T16:00:00+00:00", "outro", "muito_negativo", True),
        conv("c", "2026-11-24T12:00:00+00:00", None, None),
        conv("d", "2026-10-01T12:00:00+00:00", "financeiro", "positivo"),  # fora do período
    ]
    escs = [
        {"conversation_id": "b", "tipo": "humano", "motivo": "x", "created_at": "2026-11-26T16:00:01+00:00"},
        {"conversation_id": "a", "tipo": "sem_resposta", "created_at": "2026-11-26T15:00:02+00:00",
         "motivo": "Sem resposta na base (financeiro): Qual o prazo da rematrícula?"},
        {"conversation_id": "c", "tipo": "sem_resposta", "motivo": "Informação não encontrada na base",
         "created_at": "2026-11-24T12:00:02+00:00"},
        {"conversation_id": "c", "tipo": "erro_tecnico", "motivo": "falha", "created_at": "2026-11-24T12:00:03+00:00"},
    ]
    m = build_metrics(convs[:3], escs, 9, days=7, today=HOJE)
    assert len(m["por_dia"]) == 7 and m["por_dia"][-1]["dia"] == "2026-11-26"
    assert m["por_dia"][-1]["total"] == 2 and m["por_dia"][-1]["muito_negativo"] == 1
    assert m["por_dia"][-3]["sem_analise"] == 1
    assert m["totais"] == {"conversas": 3, "mensagens": 9, "humano": 1, "sem_resposta": 2, "erro_tecnico": 1}
    assert m["assuntos"]["sem_analise"] == 1
    assert m["lacunas"] == [{"quando": "2026-11-26T15:00:02+00:00", "especialista": "financeiro",
                             "pergunta": "Qual o prazo da rematrícula?"}]
    assert m["recentes"][0]["id"] == "b"


def test_periodo_vazio():
    m = build_metrics([], [], 0, days=30, today=HOJE)
    assert len(m["por_dia"]) == 30 and m["totais"]["conversas"] == 0 and m["lacunas"] == []
