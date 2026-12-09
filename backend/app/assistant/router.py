"""Endpoint conversacional do Assistente Inteligente de Frequência."""

from fastapi import APIRouter, Depends, Request, Response

from app.api_keys.router import get_api_key_service
from app.api_keys.service import ApiKeyService
from app.assistant.gemini_client import GeminiClient
from app.assistant.schemas import ChatRequest, ChatResponse
from app.assistant.service import AssistantService
from app.assistant.tools import AssistantToolbox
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
from app.disciplines.service import DisciplinesService
from app.integrations.suap.client import SuapClient
from app.schedule.service import ScheduleService
from app.simulator.service import SimulatorService

router = APIRouter(prefix="/assistant", tags=["assistant"])


def get_assistant_service(
    request: Request,
    settings: Settings = Depends(get_settings),
    store: SessionStore = Depends(get_session_store),
    cache: AcademicCacheStore = Depends(get_academic_cache),
    api_keys: ApiKeyService = Depends(get_api_key_service),
) -> AssistantService:
    suap_http = getattr(request.app.state, "suap_http_client", None)
    gemini_http = getattr(request.app.state, "gemini_http_client", None)
    suap = SuapClient(settings, http_client=suap_http)

    toolbox = AssistantToolbox(
        disciplines=DisciplinesService(suap, store, cache),
        schedule=ScheduleService(suap, store, cache),
        simulator=SimulatorService(cache),
        timezone_name=settings.app_timezone,
    )
    gemini = GeminiClient(settings, http_client=gemini_http)
    return AssistantService(api_keys, gemini, toolbox)


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(validate_origin)])
async def chat_with_assistant(
    body: ChatRequest,
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: AssistantService = Depends(get_assistant_service),
) -> ChatResponse:
    response.headers["Cache-Control"] = "no-store"
    return await service.chat(session, body.message, body.history)
