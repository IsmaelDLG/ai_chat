from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.auth_deps import require_authorized_user
from app.models.message import (
    MessageCreateDTO,
    MessageCreateFullDTO,
    MessageDTO,
    Role,
)
from app.services.message import MessageService

from app.api.deps import get_message_service, limit_llm_usage
from app.services.usage import UsageKind

router = APIRouter(
    prefix="/api/conversations/{conversation_id}/messages",
    tags=["message"],
    dependencies=[Depends(require_authorized_user)],
)
response_router = APIRouter(
    prefix="/api/messages",
    tags=["message"],
    dependencies=[Depends(require_authorized_user)],
)


@router.get("", response_model=list[MessageDTO])
async def get(
    conversation_id: int,
    service: MessageService = Depends(get_message_service),
):
    response: list[MessageDTO] = await service.get_messages(conversation_id)
    return response


@router.post("", response_model=MessageDTO)
async def create(
    conversation_id: int,
    dto: MessageCreateDTO,
    service: MessageService = Depends(get_message_service),
):
    fullDTO = MessageCreateFullDTO(
        **dto.model_dump(), conversation_id=conversation_id, role=Role.USER
    )
    response: MessageDTO = await service.create_message(fullDTO)

    return response


@response_router.post(
    "/{message_id}/response",
    response_model=MessageDTO,
    dependencies=[Depends(limit_llm_usage(UsageKind.RESPONSE))],
)
async def generate_response(
    message_id: int,
    service: MessageService = Depends(get_message_service),
) -> MessageDTO:
    return await service.generate_response(message_id)


@response_router.post(
    "/{message_id}/response/sse",
    dependencies=[Depends(limit_llm_usage(UsageKind.RESPONSE))],
)
async def create_stream(
    message_id: int,
    service: MessageService = Depends(get_message_service),
):
    return StreamingResponse(
        await service.generate_response_stream(message_id),
        media_type="application/x-ndjson",
    )
