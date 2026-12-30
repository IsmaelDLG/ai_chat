from datetime import datetime, timedelta, timezone as tz

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.dataaccess.db import Base
from app.dataaccess.repositories.auth_session import AuthSessionRepository
from app.services.auth import AuthService, hash_session_token


@pytest_asyncio.fixture
async def session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    async_session = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session() as db_session:
        yield db_session

    await engine.dispose()


@pytest.mark.asyncio
async def test_auth_session_is_hashed_retrievable_and_revocable(
    session: AsyncSession,
):
    repository = AuthSessionRepository(session)
    service = AuthService(repository)

    token = await service.create_session(1234, "test-user")

    assert token
    persisted = await repository.get_by_token_hash(hash_session_token(token))
    assert persisted is not None
    assert persisted.token_hash != token
    assert persisted.github_user_id == 1234
    assert persisted.github_username == "test-user"
    assert await service.get_active_session(token) == persisted

    await service.revoke_session(persisted.id)

    assert await service.get_active_session(token) is None


@pytest.mark.asyncio
async def test_login_deletes_expired_sessions(session: AsyncSession):
    repository = AuthSessionRepository(session)
    service = AuthService(repository)
    old_token = await service.create_session(1234, "test-user")
    old = await repository.get_by_token_hash(hash_session_token(old_token))
    old.expires_at = datetime.now(tz.utc) - timedelta(seconds=1)
    await session.commit()

    new_token = await service.create_session(1234, "test-user")

    assert await repository.get_by_token_hash(hash_session_token(old_token)) is None
    assert await service.get_active_session(new_token) is not None
