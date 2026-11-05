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

app = FastAPI(
    title="AI Chat API",
    version="0.1.0",
    docs_url=None,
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
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An unexpected server error occurred."},
    )


settings = get_settings()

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
