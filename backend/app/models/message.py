from pydantic import BaseModel, ConfigDict, Field, PlainSerializer
from datetime import datetime, timezone as tz
from enum import Enum
from typing import Annotated

# Máximo por mensaje del usuario. El frontend avisa con el mismo valor
# (MAX_MESSAGE_LENGTH en src/config.ts).
MAX_MESSAGE_LENGTH = 20_000


class Role(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class MessageCreateDTO(BaseModel):
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH)
    created_at: Annotated[
        datetime, PlainSerializer(lambda x: x.isoformat(timespec="milliseconds"))
    ] = Field(default_factory=lambda: datetime.now(tz.utc))


class MessageCreateFullDTO(MessageCreateDTO):
    # Sin límite: también se usa para guardar las respuestas del asistente
    content: str
    conversation_id: int
    role: Role


class MessageDTO(BaseModel):
    id: int | None = None
    conversation_id: int
    role: Role
    content: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatCompletionMessage(BaseModel):
    role: Role
    content: str
