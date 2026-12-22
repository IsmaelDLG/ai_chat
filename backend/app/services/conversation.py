import re

from app.models.conversation import ConversationCreateDTO as requestDTO
from app.models.conversation import ConversationDTO as responseDTO
from app.models.message import ChatCompletionMessage
from app.dataaccess.repositories.conversation import ConversationRepository
from app.dataaccess.repositories.message import MessageRepository
from app.core.exceptions import ConversationNotFoundError, ConversationSaveError
from app.integrations.llm.chat import generate_response

TITLE_MAX_LENGTH = 80
_THINK_BLOCK = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_TITLE_PREFIX = re.compile(r"^(title|título|titulo)\s*:\s*", re.IGNORECASE)
_TITLE_STRIP_CHARS = " \t\"'`*#«»“”‘’"


def _truncate(text: str, max_length: int = TITLE_MAX_LENGTH) -> str:
    if len(text) <= max_length:
        return text
    return text[: max_length - 1].rstrip() + "…"


def clean_title(raw_title: str, fallback: str) -> str:
    """Limpia el texto devuelto por el LLM para usarlo como título.

    Quita bloques <think>, comillas, markdown y prefijos tipo "Title:", se queda
    con la primera línea no vacía y la recorta. Si no queda nada útil, usa el
    texto de respaldo (normalmente el primer mensaje del usuario).
    """
    text = _THINK_BLOCK.sub("", raw_title)
    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    title = _TITLE_PREFIX.sub("", first_line).strip(_TITLE_STRIP_CHARS)
    if not title:
        title = " ".join(fallback.split())
    return _truncate(title) or "New conversation"


class ConversationService:
    def __init__(self, repo: ConversationRepository, msg_repo: MessageRepository):
        self.repository = repo
        self.msg_repository = msg_repo

    async def create_conversation(self, conversation: requestDTO) -> responseDTO:
        try:
            model: responseDTO = await self.repository.save(conversation)
        except Exception:
            raise ConversationSaveError()
        return model

    async def get_all_conversations(self) -> list[responseDTO]:
        models: list[responseDTO] = await self.repository.get_all()
        return models

    async def generate_title(self, conversation_id: int) -> responseDTO:
        conversation: responseDTO = await self.repository.get_by_id(conversation_id)
        if not conversation:
            raise ConversationNotFoundError(conversation_id)

        messages = await self.msg_repository.get_by_conversation_id(conversation_id)
        if not messages:
            raise ConversationNotFoundError(conversation_id)

        messages_parsed = [
            ChatCompletionMessage.model_validate(message.model_dump())
            for message in messages
        ]
        messages_parsed.append(
            ChatCompletionMessage(
                role="user",
                content="Based on the conversation so far, what would be a good title? Please, generate one in the language of the previous messages. Return it as plain text, without quotes or any other formatting. Keep it short.",
            )
        )
        first_user_message = next(
            (m.content for m in messages_parsed if m.role == "user"), ""
        )
        llm_messages = [message.model_dump() for message in messages_parsed]

        # El título no necesita búsquedas web: se genera sin herramientas
        raw_title = await generate_response(llm_messages, use_tools=False)
        title = clean_title(raw_title, fallback=first_user_message)

        conversation.title = title
        try:
            await self.repository.update_title(conversation_id, title)
        except Exception:
            raise ConversationSaveError()

        return conversation
