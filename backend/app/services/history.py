from app.models.message import ChatCompletionMessage, MessageDTO, Role


def build_llm_history(messages: list[MessageDTO], max_chars: int) -> list[dict]:
    """Convierte el historial al formato del LLM, sin pasar de `max_chars`.

    Descarta los mensajes más antiguos y conserva siempre el último.
    """
    kept: list[MessageDTO] = []
    total = 0
    for message in reversed(messages):
        total += len(message.content)
        if kept and total > max_chars:
            break
        kept.append(message)
    kept.reverse()

    # Si se ha recortado, no se empieza por una respuesta que perdió su pregunta
    if len(kept) < len(messages):
        while len(kept) > 1 and kept[0].role == Role.ASSISTANT:
            kept.pop(0)

    return [
        ChatCompletionMessage.model_validate(message.model_dump()).model_dump()
        for message in kept
    ]
