"""Orquestração do envio/atualização de feedback e geração de insights resumidos."""

from collections import Counter

from app.auth.schemas import SessionUsuario
from app.core.config import Settings
from app.core.exceptions import FeedbackForbiddenError
from app.feedback.questions import FEEDBACK_QUESTIONS, FeedbackQuestion, validate_answers
from app.feedback.schemas import (
    FeedbackHighlightsOut,
    FeedbackInsightsResponse,
    FeedbackMeResponse,
    FeedbackQuestionOut,
    FeedbackSubmitResponse,
    InsightCommentOut,
    InsightOptionStat,
    QuestionInsightOut,
)
from app.feedback.store import FeedbackStore, StoredFeedback


def _to_question_out(q: FeedbackQuestion) -> FeedbackQuestionOut:
    return FeedbackQuestionOut(
        id=q.id,
        number=q.number,
        title=q.title,
        prompt=q.prompt,
        type=q.type,
        required=q.required,
        options=list(q.options),
        scale_min=q.scale_min,
        scale_max=q.scale_max,
        max_length=q.max_length,
    )


class FeedbackService:
    def __init__(self, store: FeedbackStore, settings: Settings) -> None:
        self._store = store
        self._admin_matricula = settings.feedback_admin_matricula.strip()

    def is_admin(self, matricula: str) -> bool:
        return matricula.strip() == self._admin_matricula

    async def get_my_feedback(self, session: SessionUsuario) -> FeedbackMeResponse:
        existing = await self._store.get(session.matricula)
        return FeedbackMeResponse(
            questions=[_to_question_out(q) for q in FEEDBACK_QUESTIONS],
            submitted=existing is not None,
            answers=existing.answers if existing is not None else {},
            created_at=existing.created_at if existing is not None else None,
            updated_at=existing.updated_at if existing is not None else None,
            can_view_insights=self.is_admin(session.matricula),
        )

    async def submit(
        self, session: SessionUsuario, raw_answers: dict[str, int | str]
    ) -> FeedbackSubmitResponse:
        cleaned = validate_answers(raw_answers)
        record, is_update = await self._store.upsert(session.matricula, cleaned)
        return FeedbackSubmitResponse(
            submitted=True,
            updated=is_update,
            answers=record.answers,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )

    async def get_insights(self, session: SessionUsuario) -> FeedbackInsightsResponse:
        if not self.is_admin(session.matricula):
            raise FeedbackForbiddenError()

        records = await self._store.list_all()
        total = len(records)
        last_updated = max((r.updated_at for r in records), default=None)

        question_insights = [self._build_question_insight(q, records) for q in FEEDBACK_QUESTIONS]
        by_id = {qi.id: qi for qi in question_insights}

        highlights = FeedbackHighlightsOut(
            average_rating=by_id["q1_nota_geral"].average,
            average_clarity=by_id["q2_clareza_dados"].average,
            recommendation_rate=self._positive_rate(
                records,
                "q8_recomendacao",
                {"Com certeza", "Provavelmente sim"},
            ),
            suap_improvement_rate=self._positive_rate(
                records,
                "q3_vs_suap",
                {"Muito mais fácil", "Um pouco mais fácil"},
            ),
            top_feature=self._most_voted_option(by_id["q4_funcionalidade_util"]),
        )

        return FeedbackInsightsResponse(
            total_responses=total,
            last_updated_at=last_updated,
            highlights=highlights,
            questions=question_insights,
        )

    @staticmethod
    def _build_question_insight(
        q: FeedbackQuestion, records: list[StoredFeedback]
    ) -> QuestionInsightOut:
        values = [r.answers[q.id] for r in records if q.id in r.answers]

        if q.type == "scale":
            nums = [int(v) for v in values if isinstance(v, int)]
            total = len(nums)
            avg = round(sum(nums) / total, 2) if total > 0 else None
            counts = Counter(nums)
            assert q.scale_min is not None and q.scale_max is not None
            breakdown = [
                InsightOptionStat(
                    label=str(score),
                    count=counts.get(score, 0),
                    percentage=round((counts.get(score, 0) / total) * 100, 1) if total > 0 else 0.0,
                )
                for score in range(q.scale_max, q.scale_min - 1, -1)
            ]
            return QuestionInsightOut(
                id=q.id,
                number=q.number,
                title=q.title,
                prompt=q.prompt,
                type=q.type,
                total_answers=total,
                average=avg,
                breakdown=breakdown,
            )

        if q.type == "choice":
            choices = [str(v) for v in values]
            total = len(choices)
            counts = Counter(choices)
            breakdown = [
                InsightOptionStat(
                    label=option,
                    count=counts.get(option, 0),
                    percentage=round((counts.get(option, 0) / total) * 100, 1) if total > 0 else 0.0,
                )
                for option in q.options
            ]
            return QuestionInsightOut(
                id=q.id,
                number=q.number,
                title=q.title,
                prompt=q.prompt,
                type=q.type,
                total_answers=total,
                breakdown=breakdown,
            )

        comments = [
            InsightCommentOut(text=str(r.answers[q.id]).strip(), updated_at=r.updated_at)
            for r in records
            if q.id in r.answers and str(r.answers[q.id]).strip()
        ]
        return QuestionInsightOut(
            id=q.id,
            number=q.number,
            title=q.title,
            prompt=q.prompt,
            type=q.type,
            total_answers=len(comments),
            comments=comments,
        )

    @staticmethod
    def _positive_rate(
        records: list[StoredFeedback], question_id: str, positive_options: set[str]
    ) -> float | None:
        answers = [str(r.answers[question_id]) for r in records if question_id in r.answers]
        if not answers:
            return None
        hits = sum(1 for a in answers if a in positive_options)
        return round((hits / len(answers)) * 100, 1)

    @staticmethod
    def _most_voted_option(insight: QuestionInsightOut) -> str | None:
        if insight.total_answers == 0 or not insight.breakdown:
            return None
        winner = max(insight.breakdown, key=lambda item: item.count)
        return winner.label if winner.count > 0 else None
