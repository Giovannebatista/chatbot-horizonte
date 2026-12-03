from app.agents.base import Especialista

financeiro = Especialista(
    key="financeiro",
    nome="Calendário Acadêmico e Financeiro",
    escopo=("datas do calendário acadêmico (semestre, provas, recesso, prazos) e "
            "financeiro (mensalidade, vencimento, boleto, bolsas, descontos, negociação)."),
    regras_extras=("6. PRECISÃO MÁXIMA: datas e valores devem ser copiados exatamente da base. "
                   "Se não estiver na base, NÃO estime nem arredonde: encaminhe.\n"),
)
