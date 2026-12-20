import logging
import time
import uuid

from fastapi import FastAPI, Request, status
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html

from app.api.routes.auth import router as auth_router
from app.core.exceptions import (
    ConversationNotFoundError,
    ConversationSaveError,
    InvalidMessageRoleError,
    MessageNotFoundError,
    MessageSaveError,
    LLMNotAvailableError,
)

from app.api.routes.health import router as health_router
from app.api.routes.conversation import router as conversation_router
from app.api.routes.message import response_router as message_response_router
from app.api.routes.message import router as message_router
from app.core.config import get_settings
from app.core.logging import configure_logging

settings = get_settings()
configure_logging(settings)
logger = logging.getLogger("app")

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url=None,
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    started_at = time.perf_counter()
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR

    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        route = request.scope.get("route")
        route_template = getattr(route, "path", "/unmatched")
        logger.log(
            logging.WARNING if status_code >= 500 else logging.INFO,
            "http_request_completed",
            extra={
                "event_name": "http.request.completed",
                "request_id": request_id,
                "route": route_template,
                "method": request.method,
                "status_code": status_code,
                "duration_ms": round((time.perf_counter() - started_at) * 1000, 3),
            },
        )


@app.exception_handler(ConversationNotFoundError)
async def conversation_not_found_handler(
    request: Request, exc: ConversationNotFoundError
):
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)}
    )


@app.exception_handler(MessageSaveError)
async def message_save_handler(request: Request, exc: MessageSaveError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)}
    )


@app.exception_handler(MessageNotFoundError)
async def message_not_found_handler(request: Request, exc: MessageNotFoundError):
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)}
    )


@app.exception_handler(InvalidMessageRoleError)
async def invalid_message_role_handler(request: Request, exc: InvalidMessageRoleError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)}
    )


@app.exception_handler(ConversationSaveError)
async def conversation_save_handler(request: Request, exc: ConversationSaveError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)}
    )


@app.exception_handler(LLMNotAvailableError)
async def llm_not_available_handler(request: Request, exc: LLMNotAvailableError):
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content={"detail": str(exc)}
    )


# Generic catch-all handler for any unhandled exceptions
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", None)
    logger.error(
        "unexpected_exception",
        extra={
            "event_name": "exception.unexpected",
            "request_id": request_id,
        },
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected server error occurred."},
        headers={"X-Request-ID": request_id} if request_id else None,
    )


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.get("/docs", include_in_schema=False)
async def swagger_docs() -> HTMLResponse:
    swagger_response = get_swagger_ui_html(
        openapi_url=app.openapi_url or "/openapi.json",
        title=f"{app.title} - Swagger UI",
        swagger_ui_parameters={
            "withCredentials": True,
            "persistAuthorization": True,
        },
    )
    content = swagger_response.body.decode("utf-8")
    login_button = (
        '<div style="padding: 12px 0; text-align: right;">'
        '<a href="/api/auth/github/login?return_to=swagger" '
        'style="background: #2da44e; border-radius: 6px; color: white; '
        "display: inline-block; font-weight: 600; padding: 10px 16px; "
        'text-decoration: none;">Sign in with GitHub</a>'
        "</div>"
    )
    content = content.replace(
        '<div id="swagger-ui">',
        login_button + '<div id="swagger-ui">',
    )
    headers = {
        key: value
        for key, value in swagger_response.headers.items()
        if key.lower() != "content-length"
    }
    return HTMLResponse(
        content=content,
        status_code=swagger_response.status_code,
        headers=headers,
    )


app.include_router(health_router)
app.include_router(auth_router)
app.include_router(conversation_router)
app.include_router(message_router)
app.include_router(message_response_router)
