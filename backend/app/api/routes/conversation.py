from fastapi import APIRouter, Depends, Response

from app.api.auth_deps import require_authorized_user
from app.models.conversation import ConversationCreateDTO, ConversationDTO
from app.services.conversation import ConversationService
from app.api.deps import get_conversation_service, limit_llm_usage
from app.services.usage import UsageKind

router = APIRouter(
    prefix="/api/conversations",
    tags=["conversation"],
    dependencies=[Depends(require_authorized_user)],
)


@router.post("", response_model=ConversationDTO)
async def create(
    dto: ConversationCreateDTO,
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationDTO:
    response: ConversationDTO = await service.create_conversation(dto)
    return response


@router.get("", response_model=list[ConversationDTO])
async def get_all(
    service: ConversationService = Depends(get_conversation_service),
) -> list[ConversationDTO]:
    response: list[ConversationDTO] = await service.get_all_conversations()
    return response


@router.put(
    "/{conversation_id}/title/generate",
    response_model=ConversationDTO,
    dependencies=[Depends(limit_llm_usage(UsageKind.TITLE))],
)
async def generate_title(
    conversation_id: int,
    service: ConversationService = Depends(get_conversation_service),
) -> None:
    response: ConversationDTO = await service.generate_title(conversation_id)
    return response
