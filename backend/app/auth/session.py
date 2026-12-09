"""Gerenciamento das sessões no Redis.

Chave:  alume:session:{sid}
Valor:  {"matricula": "...", "suap_access_token": "..."}   (JSON)
TTL:    tempo restante até a expiração do access token do SUAP
"""

import json
import logging
import secrets

from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.auth.schemas import SessionUsuario
from app.core.exceptions import SessionServiceUnavailableError

logger = logging.getLogger(__name__)

_KEY_PREFIX = "alume:session:"


def generate_sid() -> str:
    """Identificador aleatório e imprevisível da sessão."""
    return secrets.token_urlsafe(32)


def _key(sid: str) -> str:
    return f"{_KEY_PREFIX}{sid}"


class SessionStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def create(
        self,
        sid: str,
        matricula: str,
        suap_access_token: str,
        ttl_seconds: int,
    ) -> None:
        """Grava a sessão com TTL. Só retorna se o Redis confirmar a gravação."""
        payload = json.dumps({"matricula": matricula, "suap_access_token": suap_access_token})
        try:
            stored = await self._redis.set(_key(sid), payload, ex=ttl_seconds)
        except RedisError as exc:
            logger.error("Falha ao gravar sessão no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc

        if not stored:
            logger.error("Redis não confirmou a gravação da sessão.")
            raise SessionServiceUnavailableError()

    async def get(self, sid: str) -> SessionUsuario | None:
        """Devolve a sessão, ou None se ela não existir (expirada ou encerrada)."""
        try:
            raw = await self._redis.get(_key(sid))
        except RedisError as exc:
            logger.error("Falha ao consultar sessão no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc

        if raw is None:
            return None

        try:
            data = json.loads(raw)
            matricula = data["matricula"]
            access_token = data["suap_access_token"]
            if not isinstance(matricula, str) or not matricula:
                raise ValueError("matricula inválida")
            return SessionUsuario(sid=sid, matricula=matricula, suap_access_token=access_token)
        except (ValueError, KeyError, TypeError):
            logger.error("Registro de sessão corrompido no Redis.")
            return None

    async def delete(self, sid: str) -> None:
        """Remove a sessão. Apagar uma sessão inexistente não é erro."""
        try:
            await self._redis.delete(_key(sid))
        except RedisError as exc:
            logger.error("Falha ao remover sessão no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc
