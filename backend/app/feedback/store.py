"""Armazenamento permanente do feedback por matrícula no Redis (sem TTL).

Chave:  alume:feedback:{matricula}
Valor:  JSON com matrícula, respostas, created_at e updated_at
TTL:    Nenhum (atualizações sobrescrevem o mesmo registro sem duplicar)
"""

import logging
from datetime import UTC, datetime

from pydantic import BaseModel, ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.exceptions import SessionServiceUnavailableError

logger = logging.getLogger(__name__)

_KEY_PREFIX = "alume:feedback:"


def _key(matricula: str) -> str:
    return f"{_KEY_PREFIX}{matricula}"


class StoredFeedback(BaseModel):
    matricula: str
    answers: dict[str, int | str]
    created_at: datetime
    updated_at: datetime


class FeedbackStore:
    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def get(self, matricula: str) -> StoredFeedback | None:
        """Recupera o feedback salvo para a matrícula, ou None se ainda não respondeu."""
        try:
            raw = await self._redis.get(_key(matricula))
        except RedisError as exc:
            logger.error("Falha ao consultar feedback no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc

        if raw is None:
            return None

        try:
            return StoredFeedback.model_validate_json(raw)
        except (ValueError, ValidationError):
            logger.warning("Registro de feedback corrompido no Redis para matrícula.")
            return None

    async def upsert(
        self, matricula: str, answers: dict[str, int | str]
    ) -> tuple[StoredFeedback, bool]:
        """Salva ou atualiza o feedback da matrícula sem expiração.

        Retorna (registro, is_update).
        """
        existing = await self.get(matricula)
        now = datetime.now(UTC)
        created_at = existing.created_at if existing is not None else now
        is_update = existing is not None

        record = StoredFeedback(
            matricula=matricula,
            answers=answers,
            created_at=created_at,
            updated_at=now,
        )
        payload = record.model_dump_json()

        try:
            stored = await self._redis.set(_key(matricula), payload)
        except RedisError as exc:
            logger.error("Falha ao gravar feedback no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc

        if not stored:
            logger.error("Redis não confirmou a gravação do feedback.")
            raise SessionServiceUnavailableError()

        return record, is_update

    async def list_all(self) -> list[StoredFeedback]:
        """Lista todos os registros de feedback salvos no Redis para agregação de insights."""
        records: list[StoredFeedback] = []
        try:
            keys: list[str] = []
            async for key in self._redis.scan_iter(match=f"{_KEY_PREFIX}*"):
                keys.append(key)

            if not keys:
                return []

            raw_values = await self._redis.mget(keys)
        except RedisError as exc:
            logger.error("Falha ao listar feedbacks no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc

        for raw in raw_values:
            if not raw:
                continue
            try:
                records.append(StoredFeedback.model_validate_json(raw))
            except (ValueError, ValidationError):
                logger.warning("Ignorando registro de feedback corrompido durante agregação.")
                continue

        records.sort(key=lambda r: r.updated_at, reverse=True)
        return records
