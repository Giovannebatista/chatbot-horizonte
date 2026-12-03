from app.db import repository


def format_knowledge(especialista: str) -> str:
    """Base do especialista em texto, para ir no prompt.

    Com 15-20 itens por especialista cabe inteira no contexto, o que é mais
    simples e mais preciso que busca vetorial. Se a base crescer muito,
    trocar por busca (full-text ou pgvector) aqui, sem mexer nos agentes.
    """
    items = repository.get_knowledge(especialista)
    if not items:
        return "(base vazia)"
    return "\n\n".join(
        f"[{i.get('categoria') or 'geral'}]\nP: {i['pergunta']}\nR: {i['resposta']}"
        for i in items
    )
