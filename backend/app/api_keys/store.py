"""Armazenamento da chave de API do Gemini no Redis, sem prazo de expiração.

Chave:  alume:apikey:{matricula}
Valor:  {"encrypted_key": "...", "updated_at": "..."}   (JSON)
TTL:    Nenhum (permanece até o usuário apagar explicitamente)
"""

import logging
from datetime import datetime

from pydantic import BaseModel, ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.exceptions import SessionServiceUnavailableError

logger = logging.getLogger(__name__)

_KEY_PREFIX = "alume:apikey:"


def _key(matricula: str) -> str:
    return f"{_KEY_PREFIX}{matricula}"


class StoredApiKey(BaseModel):
    encrypted_key: str
    updated_at: datetime


class ApiKeyStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def get(self, matricula: str) -> StoredApiKey | None:
        """Recupera o registro criptografado da matrícula, ou None se não configurado."""
        try:
            raw = await self._redis.get(_key(matricula))
        except RedisError as exc:
            logger.error("Falha ao consultar chave de API no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc

        if raw is None:
            return None

        try:
            return StoredApiKey.model_validate_json(raw)
        except (ValueError, ValidationError):
            logger.warning("Registro de chave de API corrompido no Redis.")
            return None

    async def save(self, matricula: str, record: StoredApiKey) -> None:
        """Grava a chave criptografada sem TTL (não expira)."""
        payload = record.model_dump_json()
        try:
            stored = await self._redis.set(_key(matricula), payload)
        except RedisError as exc:
            logger.error("Falha ao gravar chave de API no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc

        if not stored:
            logger.error("Redis não confirmou a gravação da chave de API.")
            raise SessionServiceUnavailableError()

    async def delete(self, matricula: str) -> None:
        """Remove a chave de API do Redis. Apagar chave inexistente não é erro."""
        try:
            await self._redis.delete(_key(matricula))
        except RedisError as exc:
            logger.error("Falha ao remover chave de API no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc
