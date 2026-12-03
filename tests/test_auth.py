import time

import pytest
from fastapi.testclient import TestClient

from app import auth, main

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def limpar_falhas():
    auth._falhas.clear()


def login(user="gerente", senha="senha-de-teste"):
    return client.post("/auth/login", json={"usuario": user, "senha": senha})


def test_token_valido_e_adulterado():
    token, _ = auth.create_token("gerente")
    assert auth.verify_token(token) == "gerente"
    assert auth.verify_token(token[:-2] + "xx") is None
    assert auth.verify_token("lixo") is None


def test_token_expirado(monkeypatch):
    token, _ = auth.create_token("gerente")
    monkeypatch.setattr(auth.time, "time", lambda: time.time() + 9 * 3600)
    assert auth.verify_token(token) is None


def test_login_ok_e_falha():
    assert login().status_code == 200 and "token" in login().json()
    assert login(senha="errada").status_code == 401


def test_bloqueia_apos_varias_falhas():
    for _ in range(auth.MAX_FALHAS):
        assert login(senha="x").status_code == 401
    assert login().status_code == 429


def test_metricas_exigem_login(monkeypatch):
    assert client.get("/dashboard/metrics").status_code == 401
    monkeypatch.setattr(main.repository, "get_conversations_since", lambda s: [])
    monkeypatch.setattr(main.repository, "get_escalations_since", lambda s: [])
    monkeypatch.setattr(main.repository, "count_messages_since", lambda s: 0)
    token = login().json()["token"]
    r = client.get("/dashboard/metrics?days=7", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.json()["totais"]["conversas"] == 0
