"""Endpoint de simulação de faltas."""

from fastapi import APIRouter, Depends, Response

from app.auth.schemas import SessionUsuario
from app.core.security import get_academic_cache, get_current_session, validate_origin
from app.disciplines.cache import AcademicCacheStore
from app.simulator.schemas import SimulationRequest, SimulationResponse
from app.simulator.service import SimulatorService

router = APIRouter(prefix="/simulator", tags=["simulator"])


def get_simulator_service(
    cache: AcademicCacheStore = Depends(get_academic_cache),
) -> SimulatorService:
    return SimulatorService(cache)


@router.post("", response_model=SimulationResponse, dependencies=[Depends(validate_origin)])
async def simulate_absences(
    body: SimulationRequest,
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: SimulatorService = Depends(get_simulator_service),
) -> SimulationResponse:
    response.headers["Cache-Control"] = "no-store"
    return await service.simulate(session, body.sigla, body.faltas_simuladas)
