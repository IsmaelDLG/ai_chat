from datetime import datetime, timedelta, timezone as tz
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.auth_deps import get_current_session
from app.api.routes import auth as auth_routes
from app.api.routes.auth import OAUTH_RETURN_COOKIE, OAUTH_STATE_COOKIE, router
from app.core.config import Settings
from app.dataaccess.models.auth_session import AuthSession
from app.services.auth import AuthService


def make_settings(**overrides) -> Settings:
    values = {
        "llm_model": "test-model",
        "db_user": "test",
        "db_password": "test",
        "db_host": "localhost",
        "db_name": "test",
        "github_client_id": "client-id",
        "github_client_secret": "client-secret",
        "github_authorized_user_id": 1234,
        "auth_cookie_secure": False,
        "frontend_url": "http://localhost:5173",
    }
    values.update(overrides)
    return Settings(**values)


def make_session(github_user_id: int = 1234) -> AuthSession:
    return AuthSession(
        id=1,
        token_hash="a" * 64,
        github_user_id=github_user_id,
        github_username="test-user",
        created_at=datetime.now(tz.utc),
        expires_at=datetime.now(tz.utc) + timedelta(hours=1),
    )


class FakeResponse:
    def __init__(self, value):
        self.value = value

    def raise_for_status(self):
        return None

    def json(self):
        return self.value


class FakeGitHubClient:
    def __init__(self):
        self.post = AsyncMock(return_value=FakeResponse({"access_token": "gh-token"}))
        self.get = AsyncMock(
            return_value=FakeResponse({"id": 1234, "login": "test-user"})
        )


@pytest.fixture
def auth_app(monkeypatch):
    settings = make_settings()
    monkeypatch.setattr(auth_routes, "get_settings", lambda: settings)
    service = MagicMock(spec=AuthService)
    service.create_session = AsyncMock(return_value="opaque-session-token")
    service.revoke_session = AsyncMock()
    github_client = FakeGitHubClient()

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[auth_routes.get_auth_service] = lambda: service
    app.dependency_overrides[auth_routes.get_github_http_client] = lambda: github_client
    return TestClient(app, follow_redirects=False), settings, service, github_client


def test_github_login_redirect_sets_one_time_state_cookie(auth_app):
    client, settings, _, _ = auth_app

    response = client.get("/api/auth/github/login")

    assert response.status_code == 302
    assert response.headers["location"].startswith(
        "https://github.com/login/oauth/authorize?"
    )
    assert "client_id=client-id" in response.headers["location"]
    assert (
        "redirect_uri=http%3A%2F%2Flocalhost%3A8000%2Fapi%2Fauth%2Fgithub%2Fcallback"
        in response.headers["location"]
    )
    state_cookie = response.headers["set-cookie"]
    assert f"{OAUTH_STATE_COOKIE}=" in state_cookie
    assert "httponly" in state_cookie.lower()
    assert "samesite=lax" in state_cookie.lower()
    assert "path=/;" in state_cookie.lower()
    assert settings.secure_cookies is False


def test_auth_cookies_are_secure_when_enabled(auth_app):
    client, settings, _, _ = auth_app
    settings.auth_cookie_secure = True

    login_response = client.get("/api/auth/github/login")

    oauth_cookies = login_response.headers.get_list("set-cookie")
    assert len(oauth_cookies) == 2
    assert all("secure" in cookie.lower() for cookie in oauth_cookies)

    client.cookies.set(OAUTH_STATE_COOKIE, "expected-state", path="/")
    client.cookies.set(OAUTH_RETURN_COOKIE, "frontend", path="/")
    callback_response = client.get(
        "/api/auth/github/callback?code=auth-code&state=expected-state"
    )
    session_cookie = next(
        cookie
        for cookie in callback_response.headers.get_list("set-cookie")
        if "ai_chat_session=" in cookie
    )
    assert "secure" in session_cookie.lower()


def test_github_login_can_request_return_to_swagger(auth_app):
    client, _, _, _ = auth_app

    response = client.get("/api/auth/github/login?return_to=swagger")

    assert response.status_code == 302
    assert any(
        f"{OAUTH_RETURN_COOKIE}=swagger" in value
        for value in response.headers.get_list("set-cookie")
    )


@pytest.mark.parametrize(
    ("return_to", "expected_redirect"),
    [
        ("frontend", "http://localhost:5173"),
        ("swagger", "/docs"),
    ],
)
def test_github_callback_validates_state_creates_session_and_redirects(
    auth_app, return_to, expected_redirect
):
    client, settings, service, github_client = auth_app
    client.cookies.set(OAUTH_STATE_COOKIE, "expected-state", path="/")
    client.cookies.set(OAUTH_RETURN_COOKIE, return_to, path="/")

    response = client.get(
        "/api/auth/github/callback?code=auth-code&state=expected-state"
    )

    assert response.status_code == 303
    assert response.headers["location"] == expected_redirect
    cookie_headers = response.headers.get_list("set-cookie")
    assert any(
        "ai_chat_session=opaque-session-token" in value for value in cookie_headers
    )
    assert any("httponly" in value.lower() for value in cookie_headers)
    service.create_session.assert_awaited_once_with(1234, "test-user")
    github_client.post.assert_awaited_once()
    github_client.get.assert_awaited_once()
    assert (
        github_client.get.await_args.kwargs["headers"]["Authorization"]
        == "Bearer gh-token"
    )


def test_github_callback_rejects_missing_state(auth_app):
    client, _, service, github_client = auth_app

    response = client.get("/api/auth/github/callback?code=auth-code&state=state")

    assert response.status_code == 400
    service.create_session.assert_not_awaited()
    github_client.post.assert_not_awaited()


def test_github_callback_rejects_non_ascii_state(auth_app):
    client, _, service, _ = auth_app
    client.cookies.set(OAUTH_STATE_COOKIE, "expected-state", path="/")

    response = client.get("/api/auth/github/callback?code=auth-code&state=%C3%B1")

    assert response.status_code == 400
    service.create_session.assert_not_awaited()


@pytest.mark.parametrize("authorized_user_id", [1234, None])
def test_github_callback_does_not_create_session_for_other_accounts(
    auth_app, authorized_user_id
):
    client, settings, service, github_client = auth_app
    settings.github_authorized_user_id = authorized_user_id
    github_client.get.return_value = FakeResponse({"id": 5678, "login": "stranger"})
    client.cookies.set(OAUTH_STATE_COOKIE, "expected-state", path="/")

    response = client.get(
        "/api/auth/github/callback?code=auth-code&state=expected-state"
    )

    assert response.status_code == 303
    assert (
        response.headers["location"] == "http://localhost:5173/?auth_error=unauthorized"
    )
    assert "ai_chat_session=" not in str(response.headers.get_list("set-cookie"))
    service.create_session.assert_not_awaited()


def test_github_oauth_is_unavailable_without_client_credentials(monkeypatch):
    monkeypatch.setattr(
        auth_routes,
        "get_settings",
        lambda: make_settings(github_client_id=None, github_client_secret=None),
    )
    app = FastAPI()
    app.include_router(router)

    response = TestClient(app).get("/api/auth/github/login")

    assert response.status_code == 503


def test_session_endpoint_reports_non_allowlisted_identity(auth_app, monkeypatch):
    client, settings, _, _ = auth_app
    settings.github_authorized_user_id = 1234
    monkeypatch.setattr(auth_routes, "get_settings", lambda: settings)
    client.app.dependency_overrides[get_current_session] = lambda: make_session(5678)

    response = client.get("/api/auth/session")

    assert response.status_code == 200
    assert response.json() == {
        "github_user_id": 5678,
        "github_username": "test-user",
        "authorized": False,
    }


def test_logout_revokes_own_session(auth_app, monkeypatch):
    client, settings, service, _ = auth_app
    monkeypatch.setattr(auth_routes, "get_settings", lambda: settings)
    session = make_session(github_user_id=5678)
    client.app.dependency_overrides[auth_routes.require_authenticated_request] = (
        lambda: session
    )

    response = client.post(
        "/api/auth/logout", headers={"Origin": settings.frontend_url}
    )

    assert response.status_code == 204
    service.revoke_session.assert_awaited_once_with(session.id)
    assert any(
        "ai_chat_session=" in value and "max-age=0" in value.lower()
        for value in response.headers.get_list("set-cookie")
    )


@pytest.mark.asyncio
async def test_auth_service_rejects_expired_session():
    expired_session = make_session()
    expired_session.expires_at = datetime.now(tz.utc) - timedelta(seconds=1)
    repository = MagicMock()
    repository.get_by_token_hash = AsyncMock(return_value=expired_session)
    service = AuthService(repository)

    assert await service.get_active_session("opaque-token") is None
