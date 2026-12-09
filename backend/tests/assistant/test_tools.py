from datetime import UTC, datetime

from app.assistant.tools import AssistantToolbox
from app.auth.schemas import SessionUsuario
from app.disciplines.cache import (
    AcademicCacheEntry,
    AcademicCacheStore,
    CachedDiario,
    CachedHorario,
)
from app.disciplines.calculator import Risco
from app.disciplines.schemas import DisciplineOut, PeriodOut
from app.disciplines.service import DisciplinesService
from app.integrations.suap.client import SuapClient
from app.schedule.service import ScheduleService
from app.simulator.service import SimulatorService
from tests.conftest import SESSION_MATRICULA, SESSION_SID


async def _seed_full_cache(redis) -> None:
    store = AcademicCacheStore(redis, ttl_seconds=18_000)
    await store.set(
        SESSION_MATRICULA,
        AcademicCacheEntry(
            periodo=PeriodOut(ano=2026, periodo=2, codigo="2026.2"),
            frequencia_geral=84.5,
            total_disciplinas=2,
            disciplinas=[
                DisciplineOut(
                    sigla="GRAD.0002",
                    nome="Banco de dados",
                    frequencia=76.0,
                    total_aulas=60,
                    aulas_cumpridas=30,
                    faltas=14,
                    limite_faltas=15,
                    faltas_restantes=1,
                    percentual_limite_consumido=93.33,
                    risco=Risco.CRITICO,
                    acima_do_limite=False,
                ),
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
                ),
            ],
            synced_at=datetime.now(UTC),
            diarios=[
                CachedDiario(
                    sigla="GRAD.0001",
                    nome="Lógica de programação",
                    professores=["Prof. A"],
                    horarios=[CachedHorario(dia="Terça", horario="18:40 - 19:30")],
                    sala="Lab 10",
                )
            ],
            schedule_synced_at=datetime.now(UTC),
        ),
    )


def _toolbox(settings, store, redis) -> AssistantToolbox:
    cache = AcademicCacheStore(redis)
    suap = SuapClient(settings)
    return AssistantToolbox(
        disciplines=DisciplinesService(suap, store, cache),
        schedule=ScheduleService(suap, store, cache),
        simulator=SimulatorService(cache),
    )


def _session() -> SessionUsuario:
    return SessionUsuario(
        sid=SESSION_SID,
        matricula=SESSION_MATRICULA,
        suap_access_token="token-suap-fake",
    )


async def test_toolbox_consulta_disciplina_alertas_agenda_e_simulacao(settings, store, redis):
    await _seed_full_cache(redis)
    toolbox = _toolbox(settings, store, redis)
    session = _session()

    geral = await toolbox.execute(session, "consultar_situacao_geral", {})
    assert geral["total_disciplinas"] == 2
    assert geral["frequencia_geral"] == 84.5

    # Busca parcial sem acento
    disc = await toolbox.execute(session, "consultar_disciplina", {"nome_ou_sigla": "logica"})
    assert disc["disciplina"]["sigla"] == "GRAD.0001"
    assert disc["disciplina"]["faltas_restantes"] == 14

    alertas = await toolbox.execute(session, "consultar_alertas_frequencia", {})
    assert alertas["total_em_alerta"] == 1
    assert alertas["total_estaveis"] == 1
    assert alertas["disciplinas_em_alerta"][0]["sigla"] == "GRAD.0002"

    aulas_terca = await toolbox.execute(session, "consultar_proximas_aulas", {"dia_semana": "terça"})
    assert aulas_terca["dia_consultado"]["chave"] == "terca"
    assert aulas_terca["dia_consultado"]["aulas"][0]["sigla"] == "GRAD.0001"

    sim = await toolbox.execute(
        session,
        "simular_ausencias",
        {"nome_ou_sigla": "logica", "faltas_simuladas": 4.0},
    )
    assert sim["simulacao"]["faltas_acumuladas"] == 8
    assert sim["simulacao"]["frequencia_projetada"] == 80.0
    assert sim["simulacao"]["faltas_restantes"] == 10


async def test_toolbox_trata_entradas_invalidas_sem_excecao(settings, store, redis):
    await _seed_full_cache(redis)
    toolbox = _toolbox(settings, store, redis)
    session = _session()

    not_found = await toolbox.execute(session, "consultar_disciplina", {"nome_ou_sigla": "Física"})
    assert "erro" in not_found
    assert len(not_found["disciplinas_disponiveis"]) == 2

    invalid_sim = await toolbox.execute(
        session, "simular_ausencias", {"nome_ou_sigla": "logica", "faltas_simuladas": -2}
    )
    assert "erro" in invalid_sim

    sim_str = await toolbox.execute(
        session,
        "simular_ausencias",
        {"nome_ou_sigla": "logica", "faltas_simuladas": "4"},
    )
    assert sim_str["simulacao"]["faltas_acumuladas"] == 8

    unknown = await toolbox.execute(session, "ferramenta_inexistente", {})
    assert "erro" in unknown
