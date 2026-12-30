from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dataaccess.models.auth_session import AuthSession


class AuthSessionRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, session: AuthSession) -> AuthSession:
        self.db.add(session)
        await self.db.commit()
        await self.db.refresh(session)
        return session

    async def get_by_token_hash(self, token_hash: str) -> AuthSession | None:
        result = await self.db.execute(
            select(AuthSession).where(AuthSession.token_hash == token_hash)
        )
        return result.scalar_one_or_none()

    async def delete_expired(self, now: datetime) -> None:
        await self.db.execute(delete(AuthSession).where(AuthSession.expires_at <= now))
        await self.db.commit()

    async def revoke(self, session_id: int) -> None:
        await self.db.execute(delete(AuthSession).where(AuthSession.id == session_id))
        await self.db.commit()
