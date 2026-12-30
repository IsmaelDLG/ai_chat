# backend/tests/services/test_conversation.py
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.conversation import ConversationCreateDTO as requestDTO
from app.models.conversation import ConversationDTO as responseDTO
from app.models.message import MessageDTO
from app.dataaccess.repositories.message import MessageRepository
from app.services.conversation import (
    TITLE_MAX_LENGTH,
    ConversationService,
    clean_title,
)
from app.core.exceptions import ConversationSaveError


@pytest.mark.asyncio
async def test_create_conversation_success():
    # Prepare

    dto_input = MagicMock(spec=requestDTO)
    expected_dto_response = MagicMock(spec=responseDTO)

    mock_conv_repository = MagicMock()
    mock_conv_repository.save = AsyncMock(return_value=expected_dto_response)
    mock_msg_repository = MagicMock()

    service = ConversationService(mock_conv_repository, mock_msg_repository)

    # Act
    result = await service.create_conversation(dto_input)

    # Test
    mock_conv_repository.save.assert_called_once_with(dto_input)

    assert result == expected_dto_response


@pytest.mark.asyncio
async def test_create_conversation_error():
    # Prepare
    mock_repository = MagicMock()

    dto_input = MagicMock(spec=requestDTO)
    expected_exception = Exception("Failed to save conversation")

    mock_repository.save = AsyncMock(side_effect=expected_exception)
    mock_msg_repository = MagicMock()

    service = ConversationService(mock_repository, mock_msg_repository)

    with pytest.raises(ConversationSaveError):
        await service.create_conversation(dto_input)


@pytest.mark.asyncio
async def test_get_all_conversations_success():
    # Prepare
    mock_repository = MagicMock()

    expected_dto_responses = [MagicMock(spec=responseDTO), MagicMock(spec=responseDTO)]
    mock_repository.get_all = AsyncMock(return_value=expected_dto_responses)
    mock_msg_repository = MagicMock()

    service = ConversationService(mock_repository, mock_msg_repository)

    # Act
    result = await service.get_all_conversations()

    # Test
    mock_repository.get_all.assert_called_once_with()
    assert len(result) == 2
    assert all(isinstance(item, responseDTO) for item in result)


@pytest.mark.parametrize(
    ("raw_title", "expected"),
    [
        ("Recetas de pasta", "Recetas de pasta"),
        ('"Recetas de pasta"', "Recetas de pasta"),
        ("**Recetas de pasta**", "Recetas de pasta"),
        ("Title: Pasta recipes", "Pasta recipes"),
        ("Título: Recetas de pasta", "Recetas de pasta"),
        ("\n\nRecetas de pasta\nOtra línea", "Recetas de pasta"),
        ("<think>\nrazonando...\n</think>\nRecetas de pasta", "Recetas de pasta"),
    ],
)
def test_clean_title_normalizes_llm_output(raw_title, expected):
    assert clean_title(raw_title, fallback="respaldo") == expected


def test_clean_title_uses_fallback_when_llm_returns_nothing():
    assert clean_title('  ""  ', fallback="¿Cómo hago\n pasta?") == "¿Cómo hago pasta?"


def test_clean_title_truncates_long_titles():
    title = clean_title("a" * 200, fallback="")
    assert len(title) == TITLE_MAX_LENGTH
    assert title.endswith("…")


def test_clean_title_has_default_when_everything_is_empty():
    assert clean_title("", fallback="") == "New conversation"


@pytest.mark.asyncio
async def test_generate_title_saves_clean_title_without_tools():
    now = datetime.now(timezone.utc)
    conversation = responseDTO(id=1, title="", created_at=now)
    history = [
        MessageDTO(
            id=1, conversation_id=1, role="user", content="Hola", created_at=now
        ),
        MessageDTO(
            id=2, conversation_id=1, role="assistant", content="¡Hola!", created_at=now
        ),
    ]
    mock_conv_repository = MagicMock()
    mock_conv_repository.get_by_id = AsyncMock(return_value=conversation)
    mock_conv_repository.update_title = AsyncMock()
    mock_msg_repository = MagicMock(spec=MessageRepository)
    mock_msg_repository.get_by_conversation_id = AsyncMock(return_value=history)

    service = ConversationService(mock_conv_repository, mock_msg_repository)

    with patch("app.services.conversation.generate_response") as generate_response:
        generate_response.return_value = '"Saludo inicial"\n'
        result = await service.generate_title(1)

    assert result.title == "Saludo inicial"
    mock_conv_repository.update_title.assert_awaited_once_with(1, "Saludo inicial")
    assert generate_response.await_args.kwargs == {"use_tools": False}
