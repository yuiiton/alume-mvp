"""Contratos de entrada e saída do módulo de feedback do MVP."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class FeedbackQuestionOut(BaseModel):
    id: str
    number: int
    title: str
    prompt: str
    type: Literal["scale", "choice", "text"]
    required: bool
    options: list[str] = []
    scale_min: int | None = None
    scale_max: int | None = None
    max_length: int = 1000


class FeedbackMeResponse(BaseModel):
    questions: list[FeedbackQuestionOut]
    submitted: bool
    answers: dict[str, int | str] = {}
    created_at: datetime | None = None
    updated_at: datetime | None = None
    can_view_insights: bool = False


class FeedbackSubmitRequest(BaseModel):
    answers: dict[str, int | str] = Field(min_length=1)


class FeedbackSubmitResponse(BaseModel):
    submitted: bool = True
    updated: bool
    answers: dict[str, int | str]
    created_at: datetime
    updated_at: datetime


class InsightOptionStat(BaseModel):
    label: str
    count: int
    percentage: float


class InsightCommentOut(BaseModel):
    text: str
    updated_at: datetime


class QuestionInsightOut(BaseModel):
    id: str
    number: int
    title: str
    prompt: str
    type: Literal["scale", "choice", "text"]
    total_answers: int
    average: float | None = None
    breakdown: list[InsightOptionStat] = []
    comments: list[InsightCommentOut] = []


class FeedbackHighlightsOut(BaseModel):
    average_rating: float | None = None
    average_clarity: float | None = None
    recommendation_rate: float | None = None
    suap_improvement_rate: float | None = None
    top_feature: str | None = None


class FeedbackInsightsResponse(BaseModel):
    total_responses: int
    last_updated_at: datetime | None = None
    highlights: FeedbackHighlightsOut
    questions: list[QuestionInsightOut]
