from datetime import datetime, timedelta, timezone as tz
import hashlib
import secrets

from app.core.config import get_settings
from app.dataaccess.models.auth_session import AuthSession
from app.dataaccess.repositories.auth_session import AuthSessionRepository


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AuthService:
    def __init__(self, repository: AuthSessionRepository):
        self.repository = repository

    async def create_session(self, github_user_id: int, github_username: str) -> str:
        token = secrets.token_urlsafe(32)
        now = datetime.now(tz.utc)
        # Limpieza de sesiones caducadas: basta con hacerla en cada login
        await self.repository.delete_expired(now)
        await self.repository.create(
            AuthSession(
                token_hash=hash_session_token(token),
                github_user_id=github_user_id,
                github_username=github_username,
                created_at=now,
                expires_at=now
                + timedelta(seconds=get_settings().auth_session_max_age_seconds),
            )
        )
        return token

    async def get_active_session(self, token: str) -> AuthSession | None:
        session = await self.repository.get_by_token_hash(hash_session_token(token))
        if session is None:
            return None

        expires_at = session.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=tz.utc)
        if expires_at <= datetime.now(tz.utc):
            return None
        return session

    async def revoke_session(self, session_id: int) -> None:
        await self.repository.revoke(session_id)
