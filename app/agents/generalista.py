"""Agente generalista: recebe a mensagem, classifica a intenção e roteia."""
import logging
from app.agents.base import AgentReply, Especialista, HANDOFF_HUMANO, HANDOFF_ERRO_TECNICO
from app.agents.matricula import matricula
from app.agents.financeiro import financeiro
from app.agents.disciplinas import disciplinas
from app.services.llm import chat_json, LLMError

log = logging.getLogger(__name__)

ESPECIALISTAS: dict[str, Especialista] = {
    e.key: e for e in (matricula, financeiro, disciplinas)
}

SYSTEM = """Você é o atendente virtual da Central de Atendimento ao Aluno do Instituto Horizonte.
Sua função é entender a mensagem e escolher a intenção. Considere o histórico da conversa
(ex.: "e quanto custa?" continua o assunto anterior).

Intenções possíveis:
- matricula: matrícula, rematrícula, trancamento, cancelamento, transferência, documentos
- financeiro: calendário acadêmico (datas, provas, recesso) e financeiro (mensalidade, boleto, bolsa)
- disciplinas: grade, pré-requisitos, carga horária, estágio, TCC, atividades complementares, frequência, notas, biblioteca
- saudacao: cumprimento, agradecimento, despedida, ou mensagem sem pedido claro
- fora_escopo: assunto sem relação com a vida acadêmica do aluno
- humano: aluno pede explicitamente falar com uma pessoa, ou reclamação grave/raiva intensa

Para saudacao, fora_escopo e humano, escreva em "resposta" uma mensagem curta, cordial, em português do Brasil
(na saudação, apresente-se e liste brevemente os assuntos que você atende; em fora_escopo, explique com educação
que só atende assuntos acadêmicos; em humano, avise que vai encaminhar a uma pessoa).
Para as demais intenções, deixe "resposta" vazio.

Responda APENAS com JSON: {"intencao": "...", "resposta": "..."}"""

FALLBACK_ERRO = ("Desculpe, estou com uma instabilidade no momento. "
                 "Tente novamente em instantes ou fale com a secretaria.")


def handle(history: list[dict]) -> AgentReply:
    """`history` inclui a última mensagem do aluno. Retorna a resposta final."""
    try:
        decisao = chat_json(SYSTEM, history, temperature=0)
        intencao = decisao.get("intencao", "fora_escopo")
        resposta = (decisao.get("resposta") or "").strip()
        log.info("intencao=%s", intencao)

        if intencao in ESPECIALISTAS:
            return ESPECIALISTAS[intencao].answer(history)
        if intencao == "humano":
            return AgentReply(resposta or "Vou encaminhar você a um atendente.", "generalista",
                              handoff=HANDOFF_HUMANO, reason="Aluno solicitou atendimento humano")
        # saudacao / fora_escopo / valor inesperado
        return AgentReply(resposta or "Posso ajudar com matrícula, calendário, financeiro e vida acadêmica.",
                          "generalista")
    except LLMError as exc:
        log.error("Erro de LLM: %s", exc)
        return AgentReply(FALLBACK_ERRO, "generalista",
                          handoff=HANDOFF_ERRO_TECNICO, reason=str(exc)[:300])
