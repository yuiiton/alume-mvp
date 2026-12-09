"""Cache acadêmico temporário no Redis, indexado pela matrícula do estudante.

Chave:  alume:academic:{matricula}
Valor:  JSON com período vigente, disciplinas (dados SUAP + cálculos) e timestamp de sincronização
TTL:    5 horas (18.000 segundos por padrão), renovado no resync e invalidado no logout/login
"""

import json
import logging
from datetime import datetime

from pydantic import BaseModel, ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.exceptions import SessionServiceUnavailableError
from app.disciplines.schemas import DisciplineOut, PeriodOut

logger = logging.getLogger(__name__)

_KEY_PREFIX = "alume:academic:"


def _key(matricula: str) -> str:
    return f"{_KEY_PREFIX}{matricula}"


class CachedHorario(BaseModel):
    dia: str
    horario: str


class CachedDiario(BaseModel):
    sigla: str
    nome: str
    professores: list[str] = []
    horarios: list[CachedHorario] = []
    sala: str | None = None


class AcademicCacheEntry(BaseModel):
    """Snapshot acadêmico persistido temporariamente no Redis."""

    periodo: PeriodOut
    frequencia_geral: float | None = None
    total_disciplinas: int = 0
    disciplinas: list[DisciplineOut] | None = None
    synced_at: datetime | None = None
    diarios: list[CachedDiario] | None = None
    schedule_synced_at: datetime | None = None


class AcademicCacheStore:
    def __init__(self, redis: Redis, ttl_seconds: int = 18_000) -> None:
        self._redis = redis
        self._ttl_seconds = ttl_seconds

    async def get(self, matricula: str) -> AcademicCacheEntry | None:
        """Retorna o snapshot acadêmico em cache, ou None em caso de cache miss/corrupção."""
        try:
            raw = await self._redis.get(_key(matricula))
        except RedisError as exc:
            logger.error("Falha ao consultar cache acadêmico no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc

        if raw is None:
            return None

        try:
            return AcademicCacheEntry.model_validate_json(raw)
        except (ValueError, ValidationError):
            logger.warning("Cache acadêmico corrompido no Redis para matrícula; tratando como miss.")
            return None

    async def set(self, matricula: str, entry: AcademicCacheEntry) -> None:
        """Grava o snapshot acadêmico no Redis com TTL (5h por padrão)."""
        payload = entry.model_dump_json()
        try:
            stored = await self._redis.set(_key(matricula), payload, ex=self._ttl_seconds)
        except RedisError as exc:
            logger.error("Falha ao gravar cache acadêmico no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc

        if not stored:
            logger.error("Redis não confirmou a gravação do cache acadêmico.")
            raise SessionServiceUnavailableError()

    async def delete(self, matricula: str) -> None:
        """Remove o cache acadêmico da matrícula (usado no logout e renovação no login)."""
        try:
            await self._redis.delete(_key(matricula))
        except RedisError as exc:
            logger.error("Falha ao remover cache acadêmico no Redis: %s", type(exc).__name__)
            raise SessionServiceUnavailableError() from exc
