from datetime import datetime, timezone as tz

from app.models.message import MessageDTO, Role
from app.services.history import build_llm_history


def make_history(*contents: str) -> list[MessageDTO]:
    """Alterna usuario/asistente empezando por el usuario."""
    return [
        MessageDTO(
            id=index,
            conversation_id=1,
            role=Role.USER if index % 2 == 0 else Role.ASSISTANT,
            content=content,
            created_at=datetime.now(tz.utc),
        )
        for index, content in enumerate(contents)
    ]


def contents(history: list[dict]) -> list[str]:
    return [message["content"] for message in history]


def test_history_under_the_limit_is_kept_whole():
    assert contents(build_llm_history(make_history("a", "b", "c"), 3)) == [
        "a",
        "b",
        "c",
    ]


def test_history_drops_oldest_and_does_not_start_with_an_answer():
    history = make_history("aaaa", "bb", "cc", "dd", "ee")

    # Caben "bb".."ee", pero "bb" es una respuesta sin su pregunta
    assert contents(build_llm_history(history, 8)) == ["cc", "dd", "ee"]


def test_last_message_is_always_kept():
    assert contents(build_llm_history(make_history("a", "b", "cccc"), 2)) == ["cccc"]
