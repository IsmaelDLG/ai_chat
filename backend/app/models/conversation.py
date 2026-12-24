from pydantic import BaseModel, ConfigDict, Field, PlainSerializer
from datetime import datetime, timezone as tz
from typing import Annotated

# Igual que la columna title de la tabla Conversations
MAX_TITLE_LENGTH = 100


class ConversationCreateDTO(BaseModel):
    title: str = Field(max_length=MAX_TITLE_LENGTH)
    created_at: Annotated[
        datetime, PlainSerializer(lambda x: x.isoformat(timespec="milliseconds"))
    ] = Field(default_factory=lambda: datetime.now(tz.utc))


class ConversationDTO(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
