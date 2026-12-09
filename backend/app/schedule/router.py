"""Endpoints de consulta e ressincronização da grade semanal (F02)."""

from fastapi import APIRouter, Depends, Request, Response

from app.auth.schemas import SessionUsuario
from app.auth.session import SessionStore
from app.core.config import Settings, get_settings
from app.core.security import (
    get_academic_cache,
    get_current_session,
    get_session_store,
    validate_origin,
)
from app.disciplines.cache import AcademicCacheStore
from app.integrations.suap.client import SuapClient
from app.schedule.schemas import ScheduleResponse
from app.schedule.service import ScheduleService

router = APIRouter(prefix="/schedule", tags=["schedule"])


def get_schedule_service(
    request: Request,
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
    cache: AcademicCacheStore = Depends(get_academic_cache),
) -> ScheduleService:
    http_client = getattr(request.app.state, "suap_http_client", None)
    return ScheduleService(SuapClient(settings, http_client=http_client), store, cache)


@router.get("", response_model=ScheduleResponse)
async def get_schedule(
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: ScheduleService = Depends(get_schedule_service),
) -> ScheduleResponse:
    response.headers["Cache-Control"] = "no-store"
    return await service.get_schedule(session)


@router.post("/sync", response_model=ScheduleResponse, dependencies=[Depends(validate_origin)])
async def sync_schedule(
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: ScheduleService = Depends(get_schedule_service),
) -> ScheduleResponse:
    response.headers["Cache-Control"] = "no-store"
    return await service.sync(session)
