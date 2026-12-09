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


def _extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def _get_counter(redis, key: str) -> int:
    try:
        raw = await redis.get(key)
        return int(raw) if raw is not None else 0
    except (RedisError, ValueError, TypeError):
        return 0


async def _incr_with_ttl(redis, key: str, ttl_seconds: int) -> int:
    try:
        attempts = await redis.incr(key)
        if attempts == 1:
            await redis.expire(key, ttl_seconds)
        return attempts
    except RedisError:
        return 0


class LoginRateLimiter:
    """Proteção contra força bruta sem bloquear turmas inteiras na mesma rede Wi-Fi (NAT).

    - Permite grande volume de logins legítimos simultâneos vindos de um mesmo IP.
    - Bloqueia excesso de falhas de senha por (IP + matrícula) e por IP.
    """

    def __init__(self, redis, settings: Settings) -> None:
        self._redis = redis
        self._settings = settings

    async def check(self, request: Request, username: str) -> None:
        client_ip = _extract_client_ip(request)
        window = self._settings.login_rate_limit_window_seconds

        burst = await _incr_with_ttl(
            self._redis, f"alume:ratelimit:login:burst:{client_ip}", window
        )
        if burst > self._settings.login_ip_burst_limit_max_attempts:
            raise RateLimitExceededError()

        account_fails = await _get_counter(
            self._redis, f"alume:ratelimit:login:fail:{client_ip}:{username}"
        )
        if account_fails >= self._settings.login_rate_limit_max_attempts:
            raise RateLimitExceededError()

        ip_fails = await _get_counter(
            self._redis, f"alume:ratelimit:login:ipfail:{client_ip}"
        )
        if ip_fails >= self._settings.login_ip_fail_limit_max_attempts:
            raise RateLimitExceededError()

    async def record_failure(self, request: Request, username: str) -> None:
        client_ip = _extract_client_ip(request)
        window = self._settings.login_rate_limit_window_seconds
        await _incr_with_ttl(
            self._redis, f"alume:ratelimit:login:fail:{client_ip}:{username}", window
        )
        await _incr_with_ttl(
            self._redis, f"alume:ratelimit:login:ipfail:{client_ip}", window
        )

    async def clear_account_failures(self, request: Request, username: str) -> None:
        client_ip = _extract_client_ip(request)
        try:
            await self._redis.delete(f"alume:ratelimit:login:fail:{client_ip}:{username}")
        except RedisError:
            return


def get_login_rate_limiter(
    redis=Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> LoginRateLimiter:
    return LoginRateLimiter(redis, settings)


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
