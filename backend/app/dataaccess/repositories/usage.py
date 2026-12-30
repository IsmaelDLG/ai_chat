from datetime import datetime, timezone as tz

from sqlalchemy import delete, select

from app.dataaccess.models.usage_event import UsageEvent
from app.dataaccess.repositories.base import BaseRepository


class UsageRepository(BaseRepository):
    async def get_timestamps_since(self, kind: str, since: datetime) -> list[datetime]:
        """Fechas de los usos posteriores a `since`, de más antigua a más reciente."""
        result = await self.session.execute(
            select(UsageEvent.created_at)
            .where(UsageEvent.kind == kind, UsageEvent.created_at > since)
            .order_by(UsageEvent.created_at.asc())
        )
        # SQLite (tests) devuelve fechas sin zona horaria: se guardan en UTC
        return [
            value if value.tzinfo else value.replace(tzinfo=tz.utc)
            for value in result.scalars().all()
        ]

    async def record(self, kind: str, now: datetime, purge_before: datetime) -> None:
        """Registra un uso y borra los que ya no cuentan para ningún límite."""
        await self.session.execute(
            delete(UsageEvent).where(UsageEvent.created_at <= purge_before)
        )
        self.session.add(UsageEvent(kind=kind, created_at=now))
        await self.session.commit()
