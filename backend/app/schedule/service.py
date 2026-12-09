"""Orquestração da grade semanal (F02) com cache compartilhado no Redis."""

import logging
from datetime import UTC, datetime

from app.auth.schemas import SessionUsuario
from app.auth.session import SessionStore
from app.core.exceptions import (
    SessionServiceUnavailableError,
    SuapTokenRejectedError,
    SuapUnavailableError,
    UnauthorizedError,
)
from app.disciplines.cache import (
    AcademicCacheEntry,
    AcademicCacheStore,
    CachedDiario,
    CachedHorario,
)
from app.disciplines.period import Period, select_current_period
from app.disciplines.schemas import PeriodOut
from app.integrations.suap.client import SuapClient
from app.integrations.suap.mapper import DiarioDisciplina
from app.schedule.organizer import organize_schedule
from app.schedule.schemas import ScheduleResponse

logger = logging.getLogger(__name__)


def _to_cached_diario(diario: DiarioDisciplina) -> CachedDiario:
    return CachedDiario(
        sigla=diario.sigla,
        nome=diario.nome,
        professores=list(diario.professores),
        horarios=[CachedHorario(dia=h.dia, horario=h.horario) for h in diario.horarios],
        sala=diario.sala,
    )


class ScheduleService:
    def __init__(
        self,
        suap: SuapClient,
        sessions: SessionStore,
        cache: AcademicCacheStore,
    ) -> None:
        self._suap = suap
        self._sessions = sessions
        self._cache = cache

    async def get_schedule(self, session: SessionUsuario) -> ScheduleResponse:
        """F02 — retorna grade semanal do cache Redis ou consulta o SUAP em cache miss."""
        cached = await self._cache.get(session.matricula)
        if (
            cached is not None
            and cached.diarios is not None
            and cached.schedule_synced_at is not None
        ):
            return ScheduleResponse(
                periodo=cached.periodo,
                dias=organize_schedule(cached.diarios),
                synced_at=cached.schedule_synced_at,
            )

        return await self._fetch_and_cache(session, existing_cache=cached)

    async def sync(self, session: SessionUsuario) -> ScheduleResponse:
        """Força consulta de períodos e diários no SUAP e atualiza o cache no Redis."""
        existing = await self._cache.get(session.matricula)
        return await self._fetch_and_cache(session, existing_cache=existing, force_period=True)

    async def _fetch_and_cache(
        self,
        session: SessionUsuario,
        *,
        existing_cache: AcademicCacheEntry | None,
        force_period: bool = False,
    ) -> ScheduleResponse:
        try:
            period_out = None if force_period or existing_cache is None else existing_cache.periodo
            if period_out is None:
                periods = await self._suap.list_periods(session.suap_access_token)
                period: Period | None = select_current_period(periods)
                if period is None:
                    logger.warning("SUAP não retornou nenhum período letivo válido.")
                    raise SuapUnavailableError(
                        "Não foi possível identificar o período letivo vigente."
                    )
                period_out = PeriodOut(
                    ano=period.year, periodo=period.number, codigo=period.diaries_code
                )

            diaries = await self._suap.list_diaries(
                session.suap_access_token, period_out.codigo
            )
        except SuapTokenRejectedError:
            await self._drop_session(session.sid, session.matricula)
            raise UnauthorizedError() from None

        cached_diarios = [_to_cached_diario(d) for d in diaries]
        now = datetime.now(UTC)

        preserve_disciplines = (
            existing_cache is not None
            and existing_cache.periodo.codigo == period_out.codigo
            and existing_cache.disciplinas is not None
        )
        entry = AcademicCacheEntry(
            periodo=period_out,
            frequencia_geral=existing_cache.frequencia_geral if preserve_disciplines else None,
            total_disciplinas=existing_cache.total_disciplinas if preserve_disciplines else 0,
            disciplinas=existing_cache.disciplinas if preserve_disciplines else None,
            synced_at=existing_cache.synced_at if preserve_disciplines else None,
            diarios=cached_diarios,
            schedule_synced_at=now,
        )
        await self._cache.set(session.matricula, entry)

        return ScheduleResponse(
            periodo=period_out,
            dias=organize_schedule(cached_diarios),
            synced_at=now,
        )

    async def _drop_session(self, sid: str, matricula: str) -> None:
        try:
            await self._sessions.delete(sid)
            await self._cache.delete(matricula)
        except SessionServiceUnavailableError:
            logger.warning("Não foi possível remover a sessão/cache após rejeição pelo SUAP.")
