"""Dependências do FastAPI para autenticação: sessão atual via cookie e validação de Origin."""

from fastapi import Depends, Request
from redis.exceptions import RedisError

from app.auth.jwt import InvalidAlumeTokenError, decode_alume_jwt
from app.auth.schemas import SessionUsuario
from app.auth.session import SessionStore
from app.core.config import Settings, get_settings
from app.core.exceptions import (
    ForbiddenOriginError,
    RateLimitExceededError,
    UnauthorizedError,
)
from app.core.redis import get_redis
from app.disciplines.cache import AcademicCacheStore


def get_session_store(redis=Depends(get_redis)) -> SessionStore:
    return SessionStore(redis)


def get_academic_cache(
    redis=Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> AcademicCacheStore:
    return AcademicCacheStore(redis, ttl_seconds=settings.academic_cache_ttl_seconds)


def validate_origin(request: Request, settings: Settings = Depends(get_settings)) -> None:
    """Proteção contra CSRF nas rotas que alteram estado (login e logout).

    O navegador sempre envia o cabeçalho Origin em requisições POST. Se ele estiver
    ausente ou fora da lista de origens autorizadas, a requisição é rejeitada.
    """
    origin = request.headers.get("origin")
    if origin is None or origin not in settings.allowed_origins:
        raise ForbiddenOriginError()


async def enforce_login_rate_limit(
    request: Request,
    redis=Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> None:
    """Limita tentativas consecutivas de login por IP usando contador com TTL no Redis."""
    forwarded = request.headers.get("x-forwarded-for")
    client_ip = (
        forwarded.split(",")[0].strip()
        if forwarded
        else (request.client.host if request.client else "unknown")
    )
    key = f"alume:ratelimit:login:{client_ip}"
    try:
        attempts = await redis.incr(key)
        if attempts == 1:
            await redis.expire(key, settings.login_rate_limit_window_seconds)
    except RedisError:
        return

    if attempts > settings.login_rate_limit_max_attempts:
        raise RateLimitExceededError()


async def get_current_session(
    request: Request,
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
) -> SessionUsuario:
    """Valida o JWT do cookie e confirma a sessão no Redis.

    Usada pelas rotas autenticadas (a partir das próximas etapas do MVP).
    """
    token = request.cookies.get(settings.cookie_name)
    if not token:
        raise UnauthorizedError()

    try:
        claims = decode_alume_jwt(token, settings)
    except InvalidAlumeTokenError:
        raise UnauthorizedError() from None

    session = await store.get(claims["sid"])
    if session is None:
        raise UnauthorizedError()
    return session
