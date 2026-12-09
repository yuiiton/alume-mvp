"""Endpoints do formulário de feedback e do painel exclusivo de insights (MVP)."""

from fastapi import APIRouter, Depends, Response

from app.auth.schemas import SessionUsuario
from app.core.config import Settings, get_settings
from app.core.redis import get_redis
from app.core.security import get_current_session, validate_origin
from app.feedback.schemas import (
    FeedbackInsightsResponse,
    FeedbackMeResponse,
    FeedbackSubmitRequest,
    FeedbackSubmitResponse,
)
from app.feedback.service import FeedbackService
from app.feedback.store import FeedbackStore

router = APIRouter(prefix="/feedback", tags=["feedback"])


def get_feedback_store(redis=Depends(get_redis)) -> FeedbackStore:
    return FeedbackStore(redis)


def get_feedback_service(
    store: FeedbackStore = Depends(get_feedback_store),
    settings: Settings = Depends(get_settings),
) -> FeedbackService:
    return FeedbackService(store, settings)


@router.get("/me", response_model=FeedbackMeResponse)
async def get_my_feedback(
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: FeedbackService = Depends(get_feedback_service),
) -> FeedbackMeResponse:
    response.headers["Cache-Control"] = "no-store"
    return await service.get_my_feedback(session)


@router.put("/me", response_model=FeedbackSubmitResponse, dependencies=[Depends(validate_origin)])
async def save_my_feedback(
    body: FeedbackSubmitRequest,
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: FeedbackService = Depends(get_feedback_service),
) -> FeedbackSubmitResponse:
    response.headers["Cache-Control"] = "no-store"
    return await service.submit(session, body.answers)


@router.get("/insights", response_model=FeedbackInsightsResponse)
async def get_feedback_insights(
    response: Response,
    session: SessionUsuario = Depends(get_current_session),
    service: FeedbackService = Depends(get_feedback_service),
) -> FeedbackInsightsResponse:
    response.headers["Cache-Control"] = "no-store"
    return await service.get_insights(session)
