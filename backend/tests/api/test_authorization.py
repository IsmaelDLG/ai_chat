from datetime import datetime, timedelta, timezone as tz

import pytest
from fastapi.testclient import TestClient

from app.api import auth_deps
from app.api.auth_deps import get_current_session
from app.core.config import Settings
from app.dataaccess.models.auth_session import AuthSession
from app.main import app


def make_settings() -> Settings:
    return Settings(
        llm_model="test-model",
        db_user="test",
        db_password="test",
        db_host="localhost",
        db_name="test",
        github_authorized_user_id=1234,
        cors_origins="http://localhost:5173",
    )


def make_session(github_user_id: int) -> AuthSession:
    return AuthSession(
        id=1,
        token_hash="a" * 64,
        github_user_id=github_user_id,
        github_username="test-user",
        created_at=datetime.now(tz.utc),
        expires_at=datetime.now(tz.utc) + timedelta(hours=1),
    )


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/conversations"),
        ("GET", "/api/conversations/1/messages"),
        ("POST", "/api/messages/1/response"),
        ("POST", "/api/messages/1/response/sse"),
        ("GET", "/api/auth/session"),
    ],
)
def test_business_routes_require_authentication(method, path):
    response = TestClient(app).request(method, path)

    assert response.status_code == 401


def test_health_remains_public():
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_swagger_and_openapi_are_public_but_business_routes_are_not():
    client = TestClient(app)

    docs_response = client.get("/docs")
    schema_response = client.get("/openapi.json")

    assert docs_response.status_code == 200
    assert "/openapi.json" in docs_response.text
    assert '"withCredentials": true' in docs_response.text
    assert '"persistAuthorization": true' in docs_response.text
    assert "Sign in with GitHub" in docs_response.text
    assert "/api/auth/github/login?return_to=swagger" in docs_response.text
    assert schema_response.status_code == 200
    assert "/api/conversations" in schema_response.json()["paths"]
    assert client.get("/api/conversations").status_code == 401


def test_authenticated_non_allowlisted_user_cannot_use_api(monkeypatch):
    monkeypatch.setattr(auth_deps, "get_settings", make_settings)
    app.dependency_overrides[get_current_session] = lambda: make_session(5678)
    try:
        response = TestClient(app).get("/api/conversations")
    finally:
        app.dependency_overrides.pop(get_current_session, None)

    assert response.status_code == 403


def test_unsafe_cookie_request_requires_trusted_origin(monkeypatch):
    monkeypatch.setattr(auth_deps, "get_settings", make_settings)
    app.dependency_overrides[get_current_session] = lambda: make_session(1234)
    try:
        response = TestClient(app).post(
            "/api/conversations",
            json={"title": "Blocked request"},
            headers={"Origin": "https://attacker.example"},
        )
    finally:
        app.dependency_overrides.pop(get_current_session, None)

    assert response.status_code == 403
    assert response.json()["detail"] == "Request origin is not allowed."


def test_csrf_trusts_the_backend_origin_for_swagger_requests():
    settings = make_settings()

    assert settings.csrf_origin_list == [
        "http://localhost:5173",
        "http://localhost:8000",
    ]


def test_cors_preflight_allows_frontend_credentials():
    response = TestClient(app).options(
        "/api/conversations",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers["access-control-allow-credentials"] == "true"
