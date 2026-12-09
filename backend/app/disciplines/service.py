"""Orquestração das consultas de disciplinas, cálculo de indicadores e cache (F03 e F04)."""

import logging
from datetime import UTC, datetime

from app.auth.schemas import SessionUsuario
from app.auth.session import SessionStore
from app.core.exceptions import (
    DisciplineNotFoundError,
    SessionServiceUnavailableError,
    SuapTokenRejectedError,
    SuapUnavailableError,
    UnauthorizedError,
)
from app.disciplines.cache import AcademicCacheEntry, AcademicCacheStore
from app.disciplines.calculator import Risco, calcular_frequencia_geral, calcular_indicador
from app.disciplines.period import Period, select_current_period
from app.disciplines.schemas import DisciplineOut, DisciplinesResponse, PeriodOut
from app.integrations.suap.client import SuapClient
from app.integrations.suap.mapper import Disciplina

logger = logging.getLogger(__name__)

# Do maior para o menor risco: as disciplinas que exigem atenção aparecem primeiro.
_RISK_ORDER = {Risco.CRITICO: 0, Risco.EM_RISCO: 1, Risco.ESTAVEL: 2}


def _to_output(disciplina: Disciplina) -> DisciplineOut:
    indicador = calcular_indicador(disciplina.total_aulas, disciplina.faltas)
    return DisciplineOut(
        sigla=disciplina.sigla,
        nome=disciplina.nome,
        frequencia=disciplina.frequencia,
        total_aulas=disciplina.total_aulas,
        aulas_cumpridas=disciplina.aulas_cumpridas,
        faltas=disciplina.faltas,
        limite_faltas=indicador.limite_faltas,
        faltas_restantes=indicador.faltas_restantes,
        percentual_limite_consumido=indicador.percentual_limite_consumido,
        risco=indicador.risco,
        acima_do_limite=indicador.acima_do_limite,
    )


def _sort_key(item: DisciplineOut) -> tuple:
    return (_RISK_ORDER[item.risco], -item.percentual_limite_consumido, item.nome.lower())


def _entry_to_response(entry: AcademicCacheEntry) -> DisciplinesResponse:
    assert entry.disciplinas is not None and entry.synced_at is not None
    return DisciplinesResponse(
        periodo=entry.periodo,
        frequencia_geral=entry.frequencia_geral,
        total_disciplinas=entry.total_disciplinas,
        disciplinas=entry.disciplinas,
        synced_at=entry.synced_at,
    )


class DisciplinesService:
    def __init__(
        self,
        suap: SuapClient,
        sessions: SessionStore,
        cache: AcademicCacheStore,
    ) -> None:
        self._suap = suap
        self._sessions = sessions
        self._cache = cache

    async def get_overview(self, session: SessionUsuario) -> DisciplinesResponse:
        """F03 + F04 — retorna disciplinas do cache Redis ou sincroniza do SUAP em cache miss."""
        cached = await self._cache.get(session.matricula)
        if cached is not None and cached.disciplinas is not None and cached.synced_at is not None:
            return _entry_to_response(cached)

        period_out = cached.periodo if cached is not None else None
        disciplines, resolved_period = await self._fetch_disciplines(session, period_out)
        items = sorted((_to_output(d) for d in disciplines), key=_sort_key)

        preserve_schedule = cached is not None and cached.periodo.codigo == resolved_period.codigo
        entry = AcademicCacheEntry(
            periodo=resolved_period,
            frequencia_geral=calcular_frequencia_geral([d.frequencia for d in disciplines]),
            total_disciplinas=len(items),
            disciplinas=items,
            synced_at=datetime.now(UTC),
            diarios=cached.diarios if preserve_schedule else None,
            schedule_synced_at=cached.schedule_synced_at if preserve_schedule else None,
        )
        await self._cache.set(session.matricula, entry)
        return _entry_to_response(entry)

    async def sync(self, session: SessionUsuario) -> DisciplinesResponse:
        """Força consulta ao SUAP, recalcula indicadores e renova o cache no Redis (TTL 5h)."""
        disciplines, resolved_period = await self._fetch_disciplines(session, period_out=None)
        items = sorted((_to_output(d) for d in disciplines), key=_sort_key)

        entry = AcademicCacheEntry(
            periodo=resolved_period,
            frequencia_geral=calcular_frequencia_geral([d.frequencia for d in disciplines]),
            total_disciplinas=len(items),
            disciplinas=items,
            synced_at=datetime.now(UTC),
        )
        await self._cache.set(session.matricula, entry)
        return _entry_to_response(entry)

    async def get_detail(self, session: SessionUsuario, sigla: str) -> DisciplineOut:
        """Detalhamento de uma disciplina, localizada pela sigla (reaproveitando o cache)."""
        overview = await self.get_overview(session)
        wanted = sigla.strip().casefold()

        for disciplina in overview.disciplinas:
            if disciplina.sigla.casefold() == wanted:
                return disciplina
        raise DisciplineNotFoundError()

    async def _fetch_disciplines(
        self,
        session: SessionUsuario,
        period_out: PeriodOut | None,
    ) -> tuple[list[Disciplina], PeriodOut]:
        try:
            if period_out is None:
                periods = await self._suap.list_periods(session.suap_access_token)
                period: Period | None = select_current_period(periods)
                if period is None:
                    logger.warning("SUAP não retornou nenhum período letivo válido.")
                    raise SuapUnavailableError(
                        "Não foi possível identificar o período letivo vigente."
                    )
                period_out = PeriodOut(
                    ano=period.year, periodo=period.number, codigo=period.disciplines_code
                )

            disciplines = await self._suap.list_disciplines(
                session.suap_access_token, period_out.codigo
            )
        except SuapTokenRejectedError:
            # O SUAP recusou o token antes do prazo: a sessão não serve mais (arquitetura 6.3).
            await self._drop_session(session.sid, session.matricula)
            raise UnauthorizedError() from None
        return disciplines, period_out

    async def _drop_session(self, sid: str, matricula: str) -> None:
        try:
            await self._sessions.delete(sid)
            await self._cache.delete(matricula)
        except SessionServiceUnavailableError:
            # O TTL do Redis ainda limpará a sessão e o cache; o usuário precisa logar de novo.
            logger.warning("Não foi possível remover a sessão/cache após rejeição pelo SUAP.")
