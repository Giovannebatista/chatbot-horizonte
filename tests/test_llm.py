"""Retry e modelo reserva do cliente LLM, com um cliente falso (sem rede, sem cota)."""
from types import SimpleNamespace

import httpx
import openai
import pytest

from app.services import llm


def status_error(code: int) -> openai.APIStatusError:
    resp = httpx.Response(code, request=httpx.Request("POST", "https://x"))
    return openai.APIStatusError("erro", response=resp, body=None)


class FakeClient:
    """`script` mapeia modelo -> lista de resultados (Exception ou texto), consumidos em ordem."""

    def __init__(self, script: dict[str, list]):
        self.script = script
        self.calls: list[str] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, model, **kwargs):
        self.calls.append(model)
        item = self.script[model].pop(0)
        if isinstance(item, Exception):
            raise item
        msg = SimpleNamespace(content=item)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


@pytest.fixture
def use_client(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)

    def _use(script):
        fake = FakeClient(script)
        monkeypatch.setattr(llm, "_client", lambda: fake)
        return fake

    return _use


def call():
    return llm.chat_json("sistema", [{"role": "user", "content": "oi"}])


def test_modelo_principal_ok(use_client):
    fake = use_client({"modelo-principal": ['{"a": 1}']})
    assert call() == {"a": 1}
    assert fake.calls == ["modelo-principal"]


def test_503_tenta_de_novo_e_depois_usa_reserva(use_client):
    fake = use_client({
        "modelo-principal": [status_error(503), status_error(503)],
        "modelo-reserva": ['{"ok": true}'],
    })
    assert call() == {"ok": True}
    assert fake.calls == ["modelo-principal", "modelo-principal", "modelo-reserva"]


def test_503_passageiro_resolve_no_retry(use_client):
    fake = use_client({"modelo-principal": [status_error(503), '{"ok": true}']})
    assert call() == {"ok": True}
    assert fake.calls == ["modelo-principal", "modelo-principal"]


def test_429_vai_direto_ao_reserva(use_client):
    fake = use_client({
        "modelo-principal": [status_error(429)],
        "modelo-reserva": ['{"ok": true}'],
    })
    assert call() == {"ok": True}
    assert fake.calls == ["modelo-principal", "modelo-reserva"]


def test_404_modelo_inexistente_vai_ao_reserva(use_client):
    fake = use_client({
        "modelo-principal": [status_error(404)],
        "modelo-reserva": ['{"ok": true}'],
    })
    assert call() == {"ok": True}
    assert fake.calls == ["modelo-principal", "modelo-reserva"]


def test_chave_invalida_falha_sem_tentar_reserva(use_client):
    fake = use_client({"modelo-principal": [status_error(401)], "modelo-reserva": ['{"x": 1}']})
    with pytest.raises(llm.LLMError, match="XAI_API_KEY"):
        call()
    assert fake.calls == ["modelo-principal"]


def test_todos_falham(use_client):
    use_client({
        "modelo-principal": [status_error(503), status_error(503)],
        "modelo-reserva": [status_error(503), status_error(503)],
    })
    with pytest.raises(llm.LLMError, match="Todos os modelos falharam"):
        call()


def test_json_invalido_tenta_de_novo(use_client):
    fake = use_client({"modelo-principal": ["isso não é json", '{"ok": true}']})
    assert call() == {"ok": True}
    assert fake.calls == ["modelo-principal", "modelo-principal"]


def test_json_com_cerca_de_codigo(use_client):
    use_client({"modelo-principal": ['```json\n{"ok": true}\n```']})
    assert call() == {"ok": True}


def test_sem_modelo_reserva_configurado(use_client, monkeypatch):
    monkeypatch.setattr(llm, "_models", lambda: ["modelo-principal"])
    fake = use_client({"modelo-principal": [status_error(503), status_error(503)]})
    with pytest.raises(llm.LLMError):
        call()
    assert fake.calls == ["modelo-principal", "modelo-principal"]
