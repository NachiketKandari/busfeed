from __future__ import annotations

from fastapi import APIRouter, Query

from ..domain.enums import Language
from ..domain.ops_schemas import OpsFeedbackDetailOut, OpsFeedbackSummaryOut
from ..services import ops as ops_service
from .deps import DbSession

router = APIRouter(tags=["feedback"])


@router.get("/feedback", response_model=list[OpsFeedbackSummaryOut])
def list_feedback(
    db: DbSession,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    rating: int | None = Query(default=None, ge=1, le=5),
    language: Language | None = None,
    has_issue: bool | None = None,
) -> list[OpsFeedbackSummaryOut]:
    return ops_service.list_feedback(
        db,
        limit=limit,
        offset=offset,
        rating=rating,
        language=language,
        has_issue=has_issue,
    )


@router.get("/feedback/{call_id}", response_model=OpsFeedbackDetailOut)
def feedback_detail(call_id: str, db: DbSession) -> OpsFeedbackDetailOut:
    return ops_service.feedback_detail(db, call_id)
