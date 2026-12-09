from datetime import UTC, datetime

from app.disciplines.cache import AcademicCacheEntry, AcademicCacheStore
from app.disciplines.calculator import Risco
from app.disciplines.schemas import DisciplineOut, PeriodOut
from tests.conftest import ORIGIN, SESSION_MATRICULA


async def _seed_cache(redis) -> None:
    store = AcademicCacheStore(redis, ttl_seconds=18_000)
    await store.set(
        SESSION_MATRICULA,
        AcademicCacheEntry(
            periodo=PeriodOut(ano=2026, periodo=2, codigo="2026.2"),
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
        ),
    )


async def test_simulator_exige_sessao(client):
    assert (
        await client.post(
            "/simulator",
            json={"sigla": "GRAD.0001", "faltas_simuladas": 2},
            headers={"Origin": ORIGIN},
        )
    ).status_code == 401


async def test_simulator_exige_origin(auth_client):
    assert (
        await auth_client.post(
            "/simulator",
            json={"sigla": "GRAD.0001", "faltas_simuladas": 2},
        )
    ).status_code == 403


async def test_simulator_retorna_409_quando_cache_esta_vazio_sem_chamar_suap(auth_client):
    response = await auth_client.post(
        "/simulator",
        json={"sigla": "GRAD.0001", "faltas_simuladas": 2},
        headers={"Origin": ORIGIN},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "ACADEMIC_DATA_NOT_CACHED"


async def test_simulator_calcula_usando_apenas_redis_e_nao_altera_dados_oficiais(auth_client, redis):
    await _seed_cache(redis)

    # Sem respx.mock: qualquer tentativa de chamar o SUAP falharia na rede.
    response = await auth_client.post(
        "/simulator",
        json={"sigla": "grad.0001", "faltas_simuladas": 4},
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["sigla"] == "GRAD.0001"
    assert body["aulas_cumpridas_atuais"] == 36
    assert body["aulas_cumpridas_projetadas"] == 40
    assert body["faltas_atuais"] == 4
    assert body["faltas_simuladas"] == 4
    assert body["faltas_acumuladas"] == 8
    assert body["limite_faltas"] == 18
    assert body["faltas_restantes"] == 10
    assert body["frequencia_atual"] == 89.0
    assert body["frequencia_projetada"] == 80.0
    assert body["risco"] == "estavel"
    assert body["acima_do_limite"] is False

    # Garante que o cache oficial no Redis permanece intacto após a simulação
    store = AcademicCacheStore(redis)
    cached = await store.get(SESSION_MATRICULA)
    assert cached is not None and cached.disciplinas is not None
    assert cached.disciplinas[0].faltas == 4
    assert cached.disciplinas[0].aulas_cumpridas == 36


async def test_simulator_disciplina_inexistente_e_validacao(auth_client, redis):
    await _seed_cache(redis)

    not_found = await auth_client.post(
        "/simulator",
        json={"sigla": "NAO.EXISTE", "faltas_simuladas": 1},
        headers={"Origin": ORIGIN},
    )
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "DISCIPLINE_NOT_FOUND"

    invalid = await auth_client.post(
        "/simulator",
        json={"sigla": "GRAD.0001", "faltas_simuladas": -1},
        headers={"Origin": ORIGIN},
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "VALIDATION_ERROR"
