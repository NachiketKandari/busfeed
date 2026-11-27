from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from ..db import get_db
from ..models import Call, Passenger
from ..serializers import serialize_passenger_min
from ..timeutils import iso_utc

router = APIRouter(tags=["passengers"])


def _passenger_stats(passenger: Passenger) -> dict:
    calls = passenger.calls
    completed = [call for call in calls if call.status == "completed"]
    ratings = [
        call.feedback.overall_rating
        for call in completed
        if call.feedback and call.feedback.overall_rating is not None
    ]
    return {
        "total_journeys": len(passenger.journeys),
        "calls_attempted": len(calls),
        "calls_completed": len(completed),
        "avg_rating": round(sum(ratings) / len(ratings), 2) if ratings else None,
        "last_journey_at": iso_utc(max((journey.completed_at for journey in passenger.journeys), default=None)),
    }


@router.get("/passengers")
def list_passengers(db: Session = Depends(get_db)) -> dict:
    passengers = db.scalars(
        select(Passenger)
        .options(
            selectinload(Passenger.journeys),
            selectinload(Passenger.calls).joinedload(Call.feedback),
        )
        .order_by(Passenger.name)
    ).all()
    items = []
    for passenger in passengers:
        data = serialize_passenger_min(passenger)
        data.update(_passenger_stats(passenger))
        items.append(data)
    return {
        "items": items,
        "summary": {
            "total": len(items),
            "consented": len([item for item in items if item["consent_status"] == "granted"]),
            "pending": len([item for item in items if item["consent_status"] == "pending"]),
            "opted_out": len([item for item in items if item["consent_status"] == "opted_out"]),
        },
    }


@router.get("/passengers/{passenger_id}")
def get_passenger(passenger_id: str, db: Session = Depends(get_db)) -> dict:
    passenger = db.scalar(
        select(Passenger)
        .options(
            selectinload(Passenger.journeys),
            selectinload(Passenger.calls).joinedload(Call.feedback),
            selectinload(Passenger.calls).joinedload(Call.journey),
        )
        .where(Passenger.id == passenger_id)
    )
    if not passenger:
        raise HTTPException(status_code=404, detail="Passenger not found")
    data = serialize_passenger_min(passenger)
    data.update(_passenger_stats(passenger))
    data["journeys"] = [
        {
            "id": journey.id,
            "route": journey.route,
            "service_name": journey.service_name,
            "completed_at": iso_utc(journey.completed_at),
            "delay_minutes": journey.delay_minutes,
        }
        for journey in sorted(passenger.journeys, key=lambda item: item.completed_at, reverse=True)
    ]
    data["calls"] = [
        {
            "id": call.id,
            "status": call.status,
            "language": call.language,
            "rating": call.feedback.overall_rating if call.feedback else None,
            "started_at": iso_utc(call.started_at),
            "duration_seconds": call.duration_seconds,
        }
        for call in sorted(passenger.calls, key=lambda item: item.started_at or item.created_at, reverse=True)
    ]
    return data
