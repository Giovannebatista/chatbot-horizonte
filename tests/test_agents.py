"""Classificação dos tipos de encaminhamento (humano / sem_resposta / erro_tecnico)."""
from app.agents import base, generalista
from app.agents.base import HANDOFF_ERRO_TECNICO, HANDOFF_HUMANO, HANDOFF_SEM_RESPOSTA
from app.services.llm import LLMError

HIST = [{"role": "user", "content": "Até quando vai o prazo da rematrícula?"}]


def especialista_com(monkeypatch, resposta: dict) -> base.Especialista:
    monkeypatch.setattr(base, "format_knowledge", lambda key: "(base de teste)")
    monkeypatch.setattr(base, "chat_json", lambda *a, **k: resposta)
    return base.Especialista("financeiro", "Financeiro", "escopo")


def test_resposta_encontrada_nao_encaminha(monkeypatch):
    esp = especialista_com(monkeypatch, {"resposta": "Até 20/01.", "encontrou_na_base": True,
                                         "precisa_humano": False})
    r = esp.answer(HIST)
    assert r.handoff is None and r.agent == "financeiro"


def test_sem_informacao_na_base_vira_sem_resposta(monkeypatch):
    esp = especialista_com(monkeypatch, {"resposta": "Não encontrei.", "encontrou_na_base": False,
                                         "precisa_humano": False})
    r = esp.answer(HIST)
    assert r.handoff == HANDOFF_SEM_RESPOSTA
    assert "rematrícula" in r.reason  # a pergunta fica registrada para revisar a base


def test_aluno_insatisfeito_vira_humano(monkeypatch):
    esp = especialista_com(monkeypatch, {"resposta": "Vou encaminhar.", "encontrou_na_base": False,
                                         "precisa_humano": True})
    assert esp.answer(HIST).handoff == HANDOFF_HUMANO


def test_erro_do_llm_vira_erro_tecnico(monkeypatch):
    def falha(*a, **k):
        raise LLMError("Todos os modelos falharam")
    monkeypatch.setattr(generalista, "chat_json", falha)
    r = generalista.handle(HIST)
    assert r.handoff == HANDOFF_ERRO_TECNICO
    assert r.agent == "generalista"


def test_pedido_de_humano_no_generalista(monkeypatch):
    monkeypatch.setattr(generalista, "chat_json",
                        lambda *a, **k: {"intencao": "humano", "resposta": "Chamando alguém."})
    assert generalista.handle(HIST).handoff == HANDOFF_HUMANO


def test_saudacao_nao_encaminha(monkeypatch):
    monkeypatch.setattr(generalista, "chat_json",
                        lambda *a, **k: {"intencao": "saudacao", "resposta": "Olá!"})
    r = generalista.handle(HIST)
    assert r.handoff is None and r.text == "Olá!"
