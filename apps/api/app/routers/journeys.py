from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..db import get_db
from ..models import Call, Journey
from ..serializers import serialize_journey

router = APIRouter(tags=["journeys"])


@router.get("/journeys")
def list_journeys(db: Session = Depends(get_db)) -> dict:
    journeys = db.scalars(
        select(Journey)
        .options(
            selectinload(Journey.passenger),
            selectinload(Journey.calls).joinedload(Call.passenger),
            selectinload(Journey.calls).joinedload(Call.journey),
            selectinload(Journey.calls).joinedload(Call.feedback),
        )
        .order_by(Journey.completed_at.desc())
    ).all()
    items = [serialize_journey(journey) for journey in journeys]
    eligible = [item for item in items if item["eligible"]]
    ready = [item for item in items if item["eligible"] and not item["last_call"]]
    return {
        "items": items,
        "summary": {
            "total": len(items),
            "eligible": len(eligible),
            "ready_to_call": len(ready),
            "called": len([item for item in eligible if item["last_call"]]),
        },
    }


@router.get("/journeys/{journey_id}")
def get_journey(journey_id: str, db: Session = Depends(get_db)) -> dict:
    journey = db.scalar(
        select(Journey)
        .options(
            selectinload(Journey.passenger),
            selectinload(Journey.calls).joinedload(Call.passenger),
            selectinload(Journey.calls).joinedload(Call.journey),
            selectinload(Journey.calls).joinedload(Call.feedback),
        )
        .where(Journey.id == journey_id)
    )
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found")
    return serialize_journey(journey)
