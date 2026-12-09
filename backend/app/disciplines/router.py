"""Endpoints de consulta de disciplinas, frequência e ressincronização."""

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
from app.disciplines.schemas import DisciplineOut, DisciplinesResponse
from app.disciplines.service import DisciplinesService
from app.integrations.suap.client import SuapClient

router = APIRouter(prefix="/disciplines", tags=["disciplines"])


def get_disciplines_service(
    request: Request,
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
    cache: AcademicCacheStore = Depends(get_academic_cache),
) -> DisciplinesService:
    http_client = getattr(request.app.state, "suap_http_client", None)
    return DisciplinesService(SuapClient(settings, http_client=http_client), store, cache)


@router.get("", response_model=DisciplinesResponse)
async def list_disciplines(
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: DisciplinesService = Depends(get_disciplines_service),
) -> DisciplinesResponse:
    response.headers["Cache-Control"] = "no-store"
    return await service.get_overview(session)


@router.post("/sync", response_model=DisciplinesResponse, dependencies=[Depends(validate_origin)])
async def sync_disciplines(
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: DisciplinesService = Depends(get_disciplines_service),
) -> DisciplinesResponse:
    response.headers["Cache-Control"] = "no-store"
    return await service.sync(session)


@router.get("/{sigla}", response_model=DisciplineOut)
async def get_discipline(
    sigla: str,
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: DisciplinesService = Depends(get_disciplines_service),
) -> DisciplineOut:
    response.headers["Cache-Control"] = "no-store"
    return await service.get_detail(session, sigla)
