"""Rota /chat com banco e agentes simulados."""
import pytest
from fastapi.testclient import TestClient

from app import main
from app.agents.base import AgentReply

CONV = "7456743a-4b5e-411f-9093-548848e4c625"


@pytest.fixture
def client(monkeypatch):
    registrados = []
    monkeypatch.setattr(main.repository, "create_conversation", lambda: CONV)
    monkeypatch.setattr(main.repository, "conversation_exists", lambda c: c == CONV)
    monkeypatch.setattr(main.repository, "add_message", lambda *a, **k: None)
    monkeypatch.setattr(main.repository, "get_history",
                        lambda c, n: [{"role": "user", "content": "oi"}])
    monkeypatch.setattr(main.repository, "create_escalation",
                        lambda conv, tipo, motivo: registrados.append(tipo))
    monkeypatch.setattr(main, "analyze_conversation", lambda c: None)
    c = TestClient(main.app)
    c.registrados = registrados
    return c


def responder(monkeypatch, reply: AgentReply):
    monkeypatch.setattr(main.generalista, "handle", lambda h: reply)


@pytest.mark.parametrize("handoff,escalated", [
    (None, False),
    ("humano", True),
    ("sem_resposta", True),
    ("erro_tecnico", False),  # falha técnica não conta como escalonamento
])
def test_flag_escalated_por_tipo(client, monkeypatch, handoff, escalated):
    responder(monkeypatch, AgentReply("texto", "generalista", handoff=handoff, reason="r"))
    r = client.post("/chat", json={"message": "oi"})
    assert r.status_code == 200
    body = r.json()
    assert body["escalated"] is escalated
    assert body["handoff"] == handoff
    assert client.registrados == ([handoff] if handoff else [])


def test_conversation_id_invalido_retorna_422(client):
    r = client.post("/chat", json={"message": "oi", "conversation_id": "string"})
    assert r.status_code == 422


def test_conversa_inexistente_retorna_404(client):
    r = client.post("/chat", json={"message": "oi",
                                   "conversation_id": "00000000-0000-0000-0000-000000000000"})
    assert r.status_code == 404
