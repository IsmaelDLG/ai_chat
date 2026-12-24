import asyncio
import math
from datetime import datetime, timedelta, timezone as tz
from enum import Enum

from app.core.config import get_settings
from app.core.exceptions import UsageLimitExceededError
from app.dataaccess.repositories.usage import UsageRepository

MINUTE = timedelta(minutes=1)
DAY = timedelta(days=1)


class UsageKind(str, Enum):
    RESPONSE = "response"
    TITLE = "title"
    WEB_SEARCH = "web_search"


class ConcurrencyLimiter:
    """Limita cuántas generaciones del LLM hay a la vez en este proceso."""

    def __init__(self) -> None:
        self.active = 0

    def acquire(self, limit: int) -> None:
        if self.active >= limit:
            raise UsageLimitExceededError("concurrency", retry_after=5)
        self.active += 1

    def release(self) -> None:
        self.active -= 1


llm_concurrency = ConcurrencyLimiter()

# Evita que dos peticiones simultáneas comprueben la cuota antes de que la otra
# la registre. Es por proceso: con varias réplicas la cuota podría excederse un poco.
_quota_lock = asyncio.Lock()


class UsageService:
    def __init__(self, repository: UsageRepository):
        self.repository = repository

    async def consume(self, kind: UsageKind) -> None:
        """Registra un uso o lanza UsageLimitExceededError si no queda cuota."""
        settings = get_settings()
        if kind == UsageKind.WEB_SEARCH:
            per_minute = settings.web_search_max_per_minute
            per_day = settings.web_search_max_per_day
        else:
            # Respuestas y títulos se cuentan por separado con los mismos límites
            per_minute = settings.llm_max_requests_per_minute
            per_day = settings.llm_max_requests_per_day

        async with _quota_lock:
            now = datetime.now(tz.utc)
            used = await self.repository.get_timestamps_since(kind.value, now - DAY)
            for reason, limit, window in (
                ("daily_quota", per_day, DAY),
                ("minute_quota", per_minute, MINUTE),
            ):
                in_window = [value for value in used if value > now - window]
                if len(in_window) >= limit:
                    # Vuelve a haber hueco cuando caduca el uso que ocupa el límite
                    available_at = in_window[-limit] + window
                    seconds = math.ceil((available_at - now).total_seconds())
                    raise UsageLimitExceededError(reason, retry_after=max(1, seconds))

            await self.repository.record(kind.value, now, purge_before=now - DAY)

    async def allow_web_search(self) -> bool:
        try:
            await self.consume(UsageKind.WEB_SEARCH)
        except UsageLimitExceededError:
            return False
        return True
