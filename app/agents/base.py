from dataclasses import dataclass
from app.services.knowledge import format_knowledge
from app.services.llm import chat_json

# Tipos de encaminhamento (coluna escalations.tipo)
HANDOFF_HUMANO = "humano"            # aluno pediu pessoa / muito insatisfeito / caso individual
HANDOFF_SEM_RESPOSTA = "sem_resposta"  # a base de conhecimento não cobre a pergunta
HANDOFF_ERRO_TECNICO = "erro_tecnico"  # falha técnica (LLM fora do ar etc.); não é atendimento


@dataclass
class AgentReply:
    text: str
    agent: str
    handoff: str | None = None
    reason: str | None = None


PROMPT_TEMPLATE = """Você é o especialista em {nome} da Central de Atendimento ao Aluno do Instituto Horizonte.
Escopo: {escopo}

REGRAS OBRIGATÓRIAS
1. Responda SOMENTE com base na BASE DE CONHECIMENTO abaixo. Nunca invente datas, valores, prazos ou regras.
2. Se a base não tiver a informação, diga isso com honestidade e coloque "encontrou_na_base": false.
3. Se a pergunta tocar outro assunto (ex.: financeiro dentro de uma pergunta de matrícula), responda a parte que você domina e avise que o outro setor cuida do restante.
4. Tom: cordial, claro e direto, em português do Brasil. Respostas curtas (máx. ~6 linhas), próprias para chat.
5. Se o aluno estiver muito insatisfeito ou o caso exigir análise individual (exceções, contestações), use "precisa_humano": true.
{regras_extras}
BASE DE CONHECIMENTO
{base}

Responda APENAS com JSON:
{{"resposta": "texto para o aluno", "encontrou_na_base": true|false, "precisa_humano": true|false}}"""


class Especialista:
    def __init__(self, key: str, nome: str, escopo: str, regras_extras: str = ""):
        self.key = key
        self.nome = nome
        self.escopo = escopo
        self.regras_extras = regras_extras

    def answer(self, history: list[dict]) -> AgentReply:
        """`history` já inclui a última mensagem do aluno."""
        system = PROMPT_TEMPLATE.format(
            nome=self.nome,
            escopo=self.escopo,
            regras_extras=self.regras_extras,
            base=format_knowledge(self.key),
        )
        out = chat_json(system, history, temperature=0.1)
        texto = out.get("resposta", "").strip() or "Desculpe, não consegui processar sua pergunta."
        encontrou = bool(out.get("encontrou_na_base", False))
        pede_humano = bool(out.get("precisa_humano", False))

        handoff = reason = None
        if pede_humano:
            handoff = HANDOFF_HUMANO
            reason = "Aluno insatisfeito ou caso que exige análise individual"
        elif not encontrou:
            handoff = HANDOFF_SEM_RESPOSTA
            pergunta = history[-1]["content"][:200] if history else ""
            reason = f"Sem resposta na base ({self.key}): {pergunta}"
        return AgentReply(text=texto, agent=self.key, handoff=handoff, reason=reason)
