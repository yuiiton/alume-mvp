"""Endpoints de login e logout."""

from fastapi import APIRouter, Depends, Request, Response

from app.auth.schemas import LoginRequest, LoginResponse
from app.auth.service import AuthService
from app.auth.session import SessionStore
from app.core.config import Settings, get_settings
from app.core.exceptions import InvalidCredentialsError
from app.core.security import (
    LoginRateLimiter,
    get_academic_cache,
    get_login_rate_limiter,
    get_session_store,
    validate_origin,
)
from app.disciplines.cache import AcademicCacheStore
from app.integrations.suap.client import SuapClient

router = APIRouter(prefix="/auth", tags=["auth"])


def get_auth_service(
    request: Request,
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
    academic_cache: AcademicCacheStore = Depends(get_academic_cache),
) -> AuthService:
    http_client = getattr(request.app.state, "suap_http_client", None)
    return AuthService(SuapClient(settings, http_client=http_client), store, settings, academic_cache)


def _cookie_attributes(settings: Settings) -> dict:
    return {
        "httponly": True,
        "secure": settings.cookie_secure,
        "samesite": "lax",
        "path": "/",
    }


@router.post(
    "/login",
    response_model=LoginResponse,
    dependencies=[Depends(validate_origin)],
)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
    rate_limiter: LoginRateLimiter = Depends(get_login_rate_limiter),
) -> LoginResponse:
    await rate_limiter.check(request, body.username)
    previous_token = request.cookies.get(settings.cookie_name)
    try:
        result = await service.login(body.username, body.password, previous_token=previous_token)
    except InvalidCredentialsError:
        await rate_limiter.record_failure(request, body.username)
        raise

    await rate_limiter.clear_account_failures(request, body.username)

    response.set_cookie(
        key=settings.cookie_name,
        value=result.jwt,
        max_age=result.ttl_seconds,
        **_cookie_attributes(settings),
    )
    response.headers["Cache-Control"] = "no-store"
    return LoginResponse()


@router.post("/logout", status_code=204, dependencies=[Depends(validate_origin)])
async def logout(
    request: Request,
    response: Response,
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> None:
    await service.logout(request.cookies.get(settings.cookie_name))

    response.delete_cookie(key=settings.cookie_name, **_cookie_attributes(settings))
