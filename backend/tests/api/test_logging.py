import json
import logging

from fastapi.testclient import TestClient

from app.api.routes import auth as auth_routes
from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.dataaccess.db import engine
from app.main import app


def _formatted_events(records):
    formatter = next(
        handler.formatter
        for handler in logging.getLogger().handlers
        if isinstance(handler.formatter, JsonFormatter)
    )
    return [
        json.loads(formatter.format(record))
        for record in records
        if getattr(record, "event_name", None)
    ]


def test_request_logs_route_template_and_excludes_query_string(caplog):
    caplog.set_level(logging.INFO, logger="app")

    response = TestClient(app).get("/health?access_token=query-secret")

    assert response.status_code == 200
    assert response.headers["x-request-id"]
    events = _formatted_events(caplog.records)
    completion = next(
        event for event in events if event["event"] == "http.request.completed"
    )
    assert completion["route"] == "/health"
    assert completion["method"] == "GET"
    assert completion["status_code"] == 200
    assert completion["request_id"] == response.headers["x-request-id"]
    assert "query-secret" not in json.dumps(events)
    assert completion["service"]
    assert completion["environment"]
    assert completion["version"]
    assert completion["timestamp"]


def test_missing_session_logs_safe_authentication_failure(caplog):
    caplog.set_level(logging.INFO, logger="app")

    response = TestClient(app).get(
        "/api/conversations/987/messages?access_token=query-secret"
    )

    assert response.status_code == 401
    events = _formatted_events(caplog.records)
    failure = next(
        event for event in events if event["event"] == "auth.session.failure"
    )
    assert failure["reason"] == "missing_session"
    assert failure["request_id"] == response.headers["x-request-id"]
    completion = next(
        event for event in events if event["event"] == "http.request.completed"
    )
    assert completion["route"] == "/api/conversations/{conversation_id}/messages"
    assert "query-secret" not in json.dumps(events)
    assert '"987"' not in json.dumps(events)


def test_oauth_callback_logs_safe_failure_reason(monkeypatch, caplog):
    settings = Settings(
        llm_model="test-model",
        db_user="test",
        db_password="test",
        db_host="localhost",
        db_name="test",
        github_client_id="client-id",
        github_client_secret="client-secret",
        auth_cookie_secure=False,
    )
    monkeypatch.setattr(auth_routes, "get_settings", lambda: settings)
    caplog.set_level(logging.INFO, logger="app")

    response = TestClient(app).get(
        "/api/auth/github/callback?code=oauth-code-secret&state=oauth-state-secret",
        headers={
            "Cookie": (
                "github_oauth_state=oauth-cookie-secret; "
                "ai_chat_session=session-token-secret"
            )
        },
    )

    assert response.status_code == 400
    events = _formatted_events(caplog.records)
    failure = next(event for event in events if event["event"] == "auth.oauth.failure")
    assert failure["reason"] == "state_mismatch"
    completion = next(
        event for event in events if event["event"] == "http.request.completed"
    )
    assert completion["route"] == "/api/auth/github/callback"
    assert "oauth-code-secret" not in json.dumps(events)
    assert "oauth-state-secret" not in json.dumps(events)
    assert "oauth-cookie-secret" not in json.dumps(events)
    assert "session-token-secret" not in json.dumps(events)


def test_unexpected_exception_logs_type_and_stack_without_exception_text(caplog):
    async def failing_endpoint():
        raise RuntimeError("sensitive exception value")

    test_path = "/_logging-test-error"
    app.add_api_route(test_path, failing_endpoint)
    route = next(
        route
        for route in app.router.routes
        if getattr(route, "path", None) == test_path
    )
    caplog.set_level(logging.INFO, logger="app")
    try:
        response = TestClient(app, raise_server_exceptions=False).get(test_path)
    finally:
        app.router.routes.remove(route)

    assert response.status_code == 500
    assert response.json() == {"detail": "An unexpected server error occurred."}
    events = _formatted_events(caplog.records)
    error = next(event for event in events if event["event"] == "exception.unexpected")
    assert error["exception"]["type"] == "RuntimeError"
    assert error["exception"]["stacktrace"]
    assert error["request_id"] == response.headers["x-request-id"]
    assert "sensitive exception value" not in json.dumps(events)


def test_sql_echo_and_uvicorn_access_logging_are_disabled():
    assert engine.echo is False
    assert logging.getLogger("uvicorn.access").disabled is True
