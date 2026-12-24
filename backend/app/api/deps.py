from collections.abc import AsyncGenerator, Callable

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import get_settings
from app.dataaccess.db import get_db

from app.dataaccess.repositories.conversation import ConversationRepository
from app.services.conversation import ConversationService

from app.dataaccess.repositories.message import MessageRepository
from app.services.message import MessageService

from app.dataaccess.repositories.usage import UsageRepository
from app.services.usage import UsageKind, UsageService, llm_concurrency


def get_conversation_repository(
    db: AsyncSession = Depends(get_db),
) -> ConversationRepository:
    return ConversationRepository(db)


def get_message_repository(
    db: AsyncSession = Depends(get_db),
) -> MessageRepository:
    return MessageRepository(db)


def get_usage_service(db: AsyncSession = Depends(get_db)) -> UsageService:
    return UsageService(UsageRepository(db))


def limit_llm_usage(kind: UsageKind) -> Callable[..., AsyncGenerator[None, None]]:
    """Dependencia que aplica la cuota y el máximo de generaciones simultáneas.

    Es una dependencia con `yield` para que el hueco se libere siempre al terminar
    la respuesta, también en streaming o si el cliente se desconecta.
    """

    async def dependency(
        usage: UsageService = Depends(get_usage_service),
    ) -> AsyncGenerator[None, None]:
        llm_concurrency.acquire(get_settings().llm_max_concurrent_requests)
        try:
            await usage.consume(kind)
            yield
        finally:
            llm_concurrency.release()

    return dependency


def get_conversation_service(
    conv_repo: ConversationRepository = Depends(get_conversation_repository),
    msg_repo: MessageRepository = Depends(get_message_repository),
) -> ConversationService:
    return ConversationService(conv_repo, msg_repo)


def get_message_service(
    msg_repo: MessageRepository = Depends(get_message_repository),
    conv_repo: ConversationRepository = Depends(get_conversation_repository),
    usage: UsageService = Depends(get_usage_service),
) -> MessageService:
    return MessageService(msg_repo, conv_repo, usage)
