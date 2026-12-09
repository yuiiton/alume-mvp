from datetime import UTC, datetime

import pytest

from app.core.exceptions import SessionServiceUnavailableError
from app.disciplines.cache import AcademicCacheEntry, AcademicCacheStore
from app.disciplines.calculator import Risco
from app.disciplines.schemas import DisciplineOut, PeriodOut
from tests.auth.test_session import _RedisQuebrado


def _sample_entry() -> AcademicCacheEntry:
    return AcademicCacheEntry(
        periodo=PeriodOut(ano=2027, periodo=1, codigo="2027.1"),
        frequencia_geral=89.0,
        total_disciplinas=1,
        disciplinas=[
            DisciplineOut(
                sigla="GRAD.0001",
                nome="Lógica de programação",
                frequencia=89.0,
                total_aulas=72,
                aulas_cumpridas=36,
                faltas=4,
                limite_faltas=18,
                faltas_restantes=14,
                percentual_limite_consumido=22.22,
                risco=Risco.ESTAVEL,
                acima_do_limite=False,
            )
        ],
        synced_at=datetime.now(UTC),
    )


async def test_grava_e_recupera_cache_com_ttl_de_5_horas(redis):
    store = AcademicCacheStore(redis, ttl_seconds=18_000)
    entry = _sample_entry()

    await store.set("202700000001", entry)
    recovered = await store.get("202700000001")

    assert recovered is not None
    assert recovered.periodo.codigo == "2027.1"
    assert recovered.disciplinas[0].sigla == "GRAD.0001"
    ttl = await redis.ttl("alume:academic:202700000001")
    assert 17_900 <= ttl <= 18_000


async def test_cache_miss_e_corrupcao_retornam_none(redis):
    store = AcademicCacheStore(redis)
    assert await store.get("inexistente") is None

    await redis.set("alume:academic:202700000001", "{json-invalido")
    assert await store.get("202700000001") is None


async def test_remove_cache_da_matricula(redis):
    store = AcademicCacheStore(redis)
    await store.set("202700000001", _sample_entry())
    await store.delete("202700000001")
    assert await store.get("202700000001") is None


async def test_redis_indisponivel_no_cache_vira_erro_de_dominio():
    store = AcademicCacheStore(_RedisQuebrado())
    with pytest.raises(SessionServiceUnavailableError):
        await store.get("202700000001")
    with pytest.raises(SessionServiceUnavailableError):
        await store.set("202700000001", _sample_entry())
    with pytest.raises(SessionServiceUnavailableError):
        await store.delete("202700000001")
