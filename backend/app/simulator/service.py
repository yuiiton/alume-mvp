"""Serviço do Simulador de Faltas: lê exclusivamente do cache Redis da matrícula."""

from app.auth.schemas import SessionUsuario
from app.core.exceptions import AcademicCacheEmptyError, DisciplineNotFoundError
from app.disciplines.cache import AcademicCacheStore
from app.disciplines.calculator import simular_faltas
from app.disciplines.schemas import DisciplineOut
from app.simulator.schemas import SimulationResponse


class SimulatorService:
    def __init__(self, cache: AcademicCacheStore) -> None:
        self._cache = cache

    async def simulate(
        self,
        session: SessionUsuario,
        sigla: str,
        faltas_simuladas: int,
    ) -> SimulationResponse:
        """Simula `faltas_simuladas` ausências futuras usando apenas o cache Redis."""
        cached = await self._cache.get(session.matricula)
        if cached is None or cached.disciplinas is None:
            raise AcademicCacheEmptyError()

        discipline = self._find_discipline(cached.disciplinas, sigla)
        if discipline is None:
            raise DisciplineNotFoundError()

        proj = simular_faltas(
            total_aulas=discipline.total_aulas,
            aulas_cumpridas=discipline.aulas_cumpridas,
            faltas_atuais=discipline.faltas,
            faltas_simuladas=faltas_simuladas,
            frequencia_atual=discipline.frequencia,
        )

        return SimulationResponse(
            sigla=discipline.sigla,
            nome=discipline.nome,
            total_aulas=discipline.total_aulas,
            aulas_cumpridas_atuais=discipline.aulas_cumpridas,
            aulas_cumpridas_projetadas=proj.aulas_cumpridas_projetadas,
            faltas_atuais=discipline.faltas,
            faltas_simuladas=proj.faltas_simuladas,
            faltas_acumuladas=proj.faltas_acumuladas,
            limite_faltas=proj.limite_faltas,
            faltas_restantes=proj.faltas_restantes,
            ultrapassou_em=proj.ultrapassou_em,
            percentual_limite_consumido=proj.percentual_limite_consumido,
            frequencia_atual=discipline.frequencia,
            frequencia_projetada=proj.frequencia_projetada,
            risco=proj.risco,
            acima_do_limite=proj.acima_do_limite,
        )

    @staticmethod
    def _find_discipline(
        disciplinas: list[DisciplineOut], sigla: str
    ) -> DisciplineOut | None:
        wanted = sigla.strip().casefold()
        for item in disciplinas:
            if item.sigla.casefold() == wanted:
                return item
        return None
