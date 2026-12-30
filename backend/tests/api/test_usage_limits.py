from datetime import datetime, timedelta, timezone as tz

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import AsyncAdaptedQueuePool

from app.api.auth_deps import require_authorized_user
from app.core.config import get_settings
from app.dataaccess.db import Base, get_db
from app.dataaccess.models import UsageEvent
from app.main import app
from app.services import message as message_module
from app.services.usage import UsageKind, llm_concurrency


@pytest.fixture
def api(monkeypatch, tmp_path):
    """API completa con una BD SQLite temporal y un LLM simulado."""
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'test.db'}", poolclass=AsyncAdaptedQueuePool
    )
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    seen = {"connections": [], "active": []}

    async def override_db():
        async with session_factory() as session:
            yield session

    async def fake_stream(messages, allow_search):
        seen["connections"].append(engine.pool.checkedout())
        seen["active"].append(llm_concurrency.active)
        yield "hola"

    async def create_tables():
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    monkeypatch.setitem(app.dependency_overrides, get_db, override_db)
    monkeypatch.setitem(app.dependency_overrides, require_authorized_user, lambda: None)
    monkeypatch.setattr(message_module, "stream_response", fake_stream)

    with TestClient(app) as client:
        client.portal.call(create_tables)
        client.seen = seen
        client.session_factory = session_factory
        yield client
        client.portal.call(engine.dispose)


def create_message(api) -> int:
    conversation = api.post("/api/conversations", json={"title": ""}).json()
    message = api.post(
        f"/api/conversations/{conversation['id']}/messages", json={"content": "Hola"}
    )
    return message.json()["id"]


def add_events(api, kind: UsageKind, count: int, age: timedelta) -> None:
    async def insert():
        async with api.session_factory() as session:
            created_at = datetime.now(tz.utc) - age
            session.add_all(
                UsageEvent(kind=kind.value, created_at=created_at) for _ in range(count)
            )
            await session.commit()

    api.portal.call(insert)


def count_events(api) -> int:
    async def count():
        async with api.session_factory() as session:
            return await session.scalar(select(func.count(UsageEvent.id)))

    return api.portal.call(count)


def test_minute_quota_returns_429_with_retry_after(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_max_requests_per_minute", 2)
    url = f"/api/messages/{create_message(api)}/response/sse"

    assert [api.post(url).status_code for _ in range(3)] == [200, 200, 429]

    response = api.post(url)
    assert 1 <= int(response.headers["retry-after"]) <= 60
    # Los intentos rechazados no consumen cuota
    assert count_events(api) == 2


def test_daily_quota_returns_429(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_max_requests_per_day", 3)
    add_events(api, UsageKind.RESPONSE, 3, age=timedelta(hours=2))

    response = api.post(f"/api/messages/{create_message(api)}/response/sse")

    assert response.status_code == 429
    assert 21 * 3600 < int(response.headers["retry-after"]) <= 22 * 3600


def test_old_and_other_kind_events_do_not_count(api, monkeypatch):
    monkeypatch.setattr(get_settings(), "llm_max_requests_per_day", 1)
    add_events(api, UsageKind.RESPONSE, 5, age=timedelta(hours=25))
    add_events(api, UsageKind.WEB_SEARCH, 1, age=timedelta(seconds=1))

    response = api.post(f"/api/messages/{create_message(api)}/response/sse")

    assert response.status_code == 200
    # Los caducados se han borrado: quedan la búsqueda y la respuesta nueva
    assert count_events(api) == 2


def test_concurrency_limit_rejects_and_slots_are_released(api, monkeypatch):
    url = f"/api/messages/{create_message(api)}/response/sse"
    limit = get_settings().llm_max_concurrent_requests

    monkeypatch.setattr(llm_concurrency, "active", limit)
    assert api.post(url).status_code == 429
    assert llm_concurrency.active == limit

    monkeypatch.setattr(llm_concurrency, "active", 0)
    assert api.post(url).status_code == 200
    assert api.post("/api/messages/9999/response/sse").status_code == 404
    assert api.seen["active"] == [1]
    assert llm_concurrency.active == 0


def test_database_connection_is_released_while_streaming(api):
    response = api.post(f"/api/messages/{create_message(api)}/response/sse")

    assert response.status_code == 200
    assert api.seen["connections"] == [0]
    # La respuesta se guarda igualmente al terminar
    assert '"id":2' in response.text.splitlines()[-1]


def test_unauthenticated_requests_do_not_consume_quota(api, monkeypatch):
    monkeypatch.delitem(app.dependency_overrides, require_authorized_user)

    assert api.post("/api/messages/1/response/sse").status_code == 401
    assert count_events(api) == 0


@pytest.mark.parametrize("content", ["", "x" * 20_001])
def test_message_size_is_validated(api, content):
    conversation = api.post("/api/conversations", json={"title": ""}).json()

    response = api.post(
        f"/api/conversations/{conversation['id']}/messages", json={"content": content}
    )

    assert response.status_code == 422


def test_title_size_is_validated(api):
    response = api.post("/api/conversations", json={"title": "x" * 101})

    assert response.status_code == 422
