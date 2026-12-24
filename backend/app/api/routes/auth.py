from collections.abc import AsyncIterator
import logging
import secrets
from typing import Literal
from urllib.parse import urlencode

import httpx2
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse

from app.api.auth_deps import (
    get_auth_service,
    get_current_session,
    require_authenticated_request,
)
from app.core.config import Settings, get_settings
from app.dataaccess.models.auth_session import AuthSession
from app.services.auth import AuthService

router = APIRouter(prefix="/api/auth", tags=["authentication"])
logger = logging.getLogger("app.security")

OAUTH_STATE_COOKIE = "github_oauth_state"
OAUTH_RETURN_COOKIE = "github_oauth_return_to"
OAUTH_STATE_MAX_AGE_SECONDS = 600
GITHUB_AUTHORIZE_URL = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_URL = "https://github.com/login/oauth/access_token"
GITHUB_USER_URL = "https://api.github.com/user"


async def get_github_http_client() -> AsyncIterator[httpx2.AsyncClient]:
    async with httpx2.AsyncClient(timeout=10.0) as client:
        yield client


def delete_oauth_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        OAUTH_STATE_COOKIE,
        path="/",
        secure=settings.secure_cookies,
        httponly=True,
        samesite="lax",
    )
    response.delete_cookie(
        OAUTH_RETURN_COOKIE,
        path="/",
        secure=settings.secure_cookies,
        httponly=True,
        samesite="lax",
    )


def callback_error_response(
    request: Request,
    settings: Settings,
    status_code: int,
    detail: str,
    reason: str,
) -> JSONResponse:
    logger.warning(
        "oauth_callback_failed",
        extra={
            "event_name": "auth.oauth.failure",
            "request_id": getattr(request.state, "request_id", None),
            "reason": reason,
        },
    )
    response = JSONResponse({"detail": detail}, status_code=status_code)
    delete_oauth_cookies(response, settings)
    return response


def require_oauth_settings(settings: Settings) -> tuple[str, str]:
    if not settings.github_client_id or not settings.github_client_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GitHub OAuth is not configured.",
        )
    return settings.github_client_id, settings.github_client_secret


@router.get("/github/login")
async def github_login(
    return_to: Literal["frontend", "swagger"] = "frontend",
) -> Response:
    settings = get_settings()
    client_id, _ = require_oauth_settings(settings)
    state = secrets.token_urlsafe(32)
    params = urlencode(
        {
            "client_id": client_id,
            "redirect_uri": settings.github_callback_url,
            "scope": "read:user",
            "state": state,
        }
    )
    response = RedirectResponse(
        f"{GITHUB_AUTHORIZE_URL}?{params}", status_code=status.HTTP_302_FOUND
    )
    response.set_cookie(
        OAUTH_STATE_COOKIE,
        state,
        max_age=OAUTH_STATE_MAX_AGE_SECONDS,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        OAUTH_RETURN_COOKIE,
        return_to,
        max_age=OAUTH_STATE_MAX_AGE_SECONDS,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/github/callback")
async def github_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    http_client: httpx2.AsyncClient = Depends(get_github_http_client),
    service: AuthService = Depends(get_auth_service),
) -> Response:
    settings = get_settings()
    client_id, client_secret = require_oauth_settings(settings)
    expected_state = request.cookies.get(OAUTH_STATE_COOKIE)
    return_to = request.cookies.get(OAUTH_RETURN_COOKIE)

    if not state:
        return callback_error_response(
            request,
            settings,
            status.HTTP_400_BAD_REQUEST,
            "Invalid or missing OAuth state.",
            "missing_state_parameter",
        )
    if not expected_state:
        return callback_error_response(
            request,
            settings,
            status.HTTP_400_BAD_REQUEST,
            "Invalid or missing OAuth state.",
            "missing_state_cookie",
        )
    if not secrets.compare_digest(
        # En bytes: con str, compare_digest falla si hay caracteres no ASCII
        state.encode("utf-8"),
        expected_state.encode("utf-8"),
    ):
        return callback_error_response(
            request,
            settings,
            status.HTTP_400_BAD_REQUEST,
            "Invalid or missing OAuth state.",
            "state_mismatch",
        )
    if error or not code:
        return callback_error_response(
            request,
            settings,
            status.HTTP_400_BAD_REQUEST,
            "GitHub authorization was not completed.",
            "authorization_not_completed",
        )

    try:
        token_response = await http_client.post(
            GITHUB_TOKEN_URL,
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": settings.github_callback_url,
            },
            headers={"Accept": "application/json"},
        )
        token_response.raise_for_status()
        token_data = token_response.json()
    except httpx2.HTTPError:
        return callback_error_response(
            request,
            settings,
            status.HTTP_502_BAD_GATEWAY,
            "GitHub token exchange failed.",
            "token_exchange_failed",
        )
    except ValueError:
        return callback_error_response(
            request,
            settings,
            status.HTTP_502_BAD_GATEWAY,
            "GitHub returned an invalid token response.",
            "invalid_token_response",
        )

    access_token = (
        token_data.get("access_token") if isinstance(token_data, dict) else None
    )
    if not isinstance(access_token, str) or not access_token:
        return callback_error_response(
            request,
            settings,
            status.HTTP_502_BAD_GATEWAY,
            "GitHub did not return an access token.",
            "missing_access_token",
        )

    try:
        user_response = await http_client.get(
            GITHUB_USER_URL,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {access_token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "ai-chat",
            },
        )
        user_response.raise_for_status()
        user_data = user_response.json()
    except httpx2.HTTPError:
        return callback_error_response(
            request,
            settings,
            status.HTTP_502_BAD_GATEWAY,
            "GitHub profile lookup failed.",
            "profile_lookup_failed",
        )
    except ValueError:
        return callback_error_response(
            request,
            settings,
            status.HTTP_502_BAD_GATEWAY,
            "GitHub returned an invalid profile response.",
            "invalid_profile_response",
        )

    github_user_id = user_data.get("id") if isinstance(user_data, dict) else None
    github_username = user_data.get("login") if isinstance(user_data, dict) else None
    if (
        not isinstance(github_user_id, int)
        or isinstance(github_user_id, bool)
        or not isinstance(github_username, str)
        or not github_username
    ):
        return callback_error_response(
            request,
            settings,
            status.HTTP_502_BAD_GATEWAY,
            "GitHub profile response is missing a valid user identity.",
            "invalid_user_identity",
        )

    # Solo se crean sesiones para la cuenta permitida: así una cuenta ajena no
    # puede llenar la tabla de sesiones
    if github_user_id != settings.github_authorized_user_id:
        logger.warning(
            "oauth_login_denied",
            extra={
                "event_name": "auth.oauth.denied",
                "request_id": getattr(request.state, "request_id", None),
                "reason": "not_allowlisted",
            },
        )
        response = RedirectResponse(
            f"{settings.frontend_url.rstrip('/')}/?auth_error=unauthorized",
            status_code=status.HTTP_303_SEE_OTHER,
        )
        delete_oauth_cookies(response, settings)
        return response

    session_token = await service.create_session(github_user_id, github_username)
    logger.info(
        "oauth_login_succeeded",
        extra={
            "event_name": "auth.oauth.success",
            "request_id": getattr(request.state, "request_id", None),
            "reason": "authorized_login",
        },
    )
    redirect_url = "/docs" if return_to == "swagger" else settings.frontend_url
    response = RedirectResponse(redirect_url, status_code=status.HTTP_303_SEE_OTHER)
    delete_oauth_cookies(response, settings)
    response.set_cookie(
        settings.auth_session_cookie_name,
        session_token,
        max_age=settings.auth_session_max_age_seconds,
        httponly=True,
        secure=settings.secure_cookies,
        samesite=settings.auth_cookie_samesite,
        path="/",
    )
    return response


@router.get("/session")
async def get_session(
    session: AuthSession = Depends(get_current_session),
) -> dict[str, int | str | bool]:
    authorized_user_id = get_settings().github_authorized_user_id
    return {
        "github_user_id": session.github_user_id,
        "github_username": session.github_username,
        "authorized": (
            authorized_user_id is not None
            and session.github_user_id == authorized_user_id
        ),
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    session: AuthSession = Depends(require_authenticated_request),
    service: AuthService = Depends(get_auth_service),
) -> None:
    settings = get_settings()
    await service.revoke_session(session.id)
    response.delete_cookie(
        settings.auth_session_cookie_name,
        path="/",
        secure=settings.secure_cookies,
        httponly=True,
        samesite=settings.auth_cookie_samesite,
    )
