import logging
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.dataaccess.db import get_db
from app.dataaccess.models.auth_session import AuthSession
from app.dataaccess.repositories.auth_session import AuthSessionRepository
from app.services.auth import AuthService

logger = logging.getLogger("app.security")


def get_auth_service(db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(AuthSessionRepository(db))


async def get_current_session(
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> AuthSession:
    settings = get_settings()
    token = request.cookies.get(settings.auth_session_cookie_name)
    if not token:
        logger.warning(
            "authentication_failed",
            extra={
                "event_name": "auth.session.failure",
                "request_id": getattr(request.state, "request_id", None),
                "reason": "missing_session",
            },
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    session = await service.get_active_session(token)
    if session is None:
        logger.warning(
            "authentication_failed",
            extra={
                "event_name": "auth.session.failure",
                "request_id": getattr(request.state, "request_id", None),
                "reason": "invalid_session",
            },
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session.",
        )
    return session


def validate_csrf_origin(request: Request) -> None:
    if request.method.upper() not in {"POST", "PUT", "PATCH", "DELETE"}:
        return

    origin = request.headers.get("origin")
    if origin is None:
        referer = request.headers.get("referer")
        if referer is not None:
            parsed_referer = urlsplit(referer)
            if parsed_referer.scheme and parsed_referer.netloc:
                origin = f"{parsed_referer.scheme}://{parsed_referer.netloc}"

    if origin not in get_settings().csrf_origin_list:
        logger.warning(
            "csrf_rejected",
            extra={
                "event_name": "auth.csrf.rejected",
                "request_id": getattr(request.state, "request_id", None),
                "reason": "untrusted_origin",
            },
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Request origin is not allowed.",
        )


async def require_authorized_user(
    request: Request,
    session: AuthSession = Depends(get_current_session),
) -> AuthSession:
    validate_csrf_origin(request)

    authorized_user_id = get_settings().github_authorized_user_id
    if authorized_user_id is None:
        logger.error(
            "authorization_unavailable",
            extra={
                "event_name": "auth.authorization.failure",
                "request_id": getattr(request.state, "request_id", None),
                "reason": "allowlist_not_configured",
            },
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GitHub authorization is not configured.",
        )
    if session.github_user_id != authorized_user_id:
        logger.warning(
            "authorization_denied",
            extra={
                "event_name": "auth.authorization.failure",
                "request_id": getattr(request.state, "request_id", None),
                "reason": "not_allowlisted",
            },
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This GitHub account is not authorized to use the API.",
        )
    return session


async def require_authenticated_request(
    request: Request,
    session: AuthSession = Depends(get_current_session),
) -> AuthSession:
    validate_csrf_origin(request)
    return session
