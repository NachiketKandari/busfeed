from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Campaign, Question
from ..schemas import CampaignPatch, QuestionsUpdateRequest
from ..serializers import serialize_campaign, serialize_question
from ..timeutils import iso_utc

router = APIRouter(tags=["campaigns"])


def _campaign(db: Session) -> Campaign:
    campaign = db.scalar(select(Campaign).limit(1))
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found. Seed the demo data first.")
    return campaign


def _validate_time(value: str, field: str) -> str:
    try:
        datetime.strptime(value, "%H:%M")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"{field} must use HH:MM.") from exc
    return value


@router.get("/campaign")
def get_campaign(db: Session = Depends(get_db)) -> dict:
    campaign = _campaign(db)
    questions = db.scalars(select(Question).order_by(Question.sort_order)).all()
    return {
        "campaign": serialize_campaign(campaign),
        "questions": [serialize_question(question) for question in questions],
        "updated_at": iso_utc(campaign.updated_at),
    }


@router.patch("/campaign")
def update_campaign(body: CampaignPatch, db: Session = Depends(get_db)) -> dict:
    campaign = _campaign(db)
    data = body.model_dump(exclude_unset=True)
    if "call_window_start" in data:
        data["call_window_start"] = _validate_time(data["call_window_start"], "call_window_start")
    if "call_window_end" in data:
        data["call_window_end"] = _validate_time(data["call_window_end"], "call_window_end")
    for key, value in data.items():
        setattr(campaign, key, value)
    db.commit()
    db.refresh(campaign)
    return serialize_campaign(campaign)


@router.put("/questions")
def update_questions(body: QuestionsUpdateRequest, db: Session = Depends(get_db)) -> dict:
    questions = {question.id: question for question in db.scalars(select(Question)).all()}
    unknown = [item.id for item in body.questions if item.id not in questions]
    if unknown:
        raise HTTPException(status_code=404, detail=f"Unknown question IDs: {', '.join(unknown)}")
    for patch in body.questions:
        question = questions[patch.id]
        for key, value in patch.model_dump(exclude_unset=True, exclude={"id"}).items():
            setattr(question, key, value)
    db.commit()
    ordered = db.scalars(select(Question).order_by(Question.sort_order)).all()
    return {"items": [serialize_question(question) for question in ordered]}
