"""Endpoints para gerenciamento da chave de API do Gemini do usuário."""

from fastapi import APIRouter, Depends, Response

from app.api_keys.schemas import ApiKeyStatusResponse, SaveApiKeyRequest
from app.api_keys.service import ApiKeyService
from app.api_keys.store import ApiKeyStore
from app.auth.schemas import SessionUsuario
from app.core.config import Settings, get_settings
from app.core.redis import get_redis
from app.core.security import get_current_session, validate_origin

router = APIRouter(prefix="/api-key", tags=["api-key"])


def get_api_key_store(redis=Depends(get_redis)) -> ApiKeyStore:
    return ApiKeyStore(redis)


def get_api_key_service(
    store: ApiKeyStore = Depends(get_api_key_store),
    settings: Settings = Depends(get_settings),
) -> ApiKeyService:
    return ApiKeyService(store, settings)


@router.get("", response_model=ApiKeyStatusResponse)
async def get_api_key_status(
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: ApiKeyService = Depends(get_api_key_service),
) -> ApiKeyStatusResponse:
    response.headers["Cache-Control"] = "no-store"
    return await service.get_status(session.matricula)


@router.put("", response_model=ApiKeyStatusResponse, dependencies=[Depends(validate_origin)])
async def save_api_key(
    body: SaveApiKeyRequest,
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: ApiKeyService = Depends(get_api_key_service),
) -> ApiKeyStatusResponse:
    response.headers["Cache-Control"] = "no-store"
    return await service.save(session.matricula, body.api_key)


@router.delete("", status_code=204, dependencies=[Depends(validate_origin)])
async def delete_api_key(
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: ApiKeyService = Depends(get_api_key_service),
) -> None:
    response.headers["Cache-Control"] = "no-store"
    await service.delete(session.matricula)
