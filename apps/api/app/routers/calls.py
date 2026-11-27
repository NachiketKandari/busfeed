from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from ..config import settings
from ..db import get_db
from ..models import Call, Complaint, Journey, Passenger
from ..schemas import ComplaintPatch, LiveCallRequest
from ..serializers import serialize_call_detail, serialize_call_summary, serialize_complaint
from ..services.bolna import BolnaError, place_live_call
from ..timeutils import iso_utc, utcnow

router = APIRouter(tags=["calls"])


def _call_query():
    return select(Call).options(
        joinedload(Call.passenger),
        joinedload(Call.journey),
        joinedload(Call.feedback),
        joinedload(Call.complaint),
        selectinload(Call.turns),
        selectinload(Call.events),
    )


@router.get("/calls")
def list_calls(limit: int = 200, db: Session = Depends(get_db)) -> dict:
    limit = max(1, min(limit, 500))
    calls = db.scalars(
        _call_query()
        .order_by(Call.started_at.desc())
        .limit(limit)
    ).all()
    return {"items": [serialize_call_summary(call) for call in calls], "total": len(calls)}


@router.get("/calls/{call_id}")
def get_call(call_id: str, db: Session = Depends(get_db)) -> dict:
    call = db.scalar(_call_query().where(Call.id == call_id))
    if not call:
        raise HTTPException(status_code=404, detail="Call not found")
    return serialize_call_detail(call)


@router.patch("/complaints/{complaint_id}")
def update_complaint(complaint_id: str, body: ComplaintPatch, db: Session = Depends(get_db)) -> dict:
    complaint = db.scalar(
        select(Complaint)
        .options(
            joinedload(Complaint.call).joinedload(Call.passenger),
            joinedload(Complaint.call).joinedload(Call.journey),
            joinedload(Complaint.call).joinedload(Call.feedback),
        )
        .where(Complaint.id == complaint_id)
    )
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    complaint.status = body.status
    complaint.resolved_at = utcnow() if body.status == "resolved" else None
    db.commit()
    db.refresh(complaint)
    return serialize_complaint(complaint) or {}


@router.post("/calls/live")
def create_live_call(body: LiveCallRequest, db: Session = Depends(get_db)) -> dict:
    if not body.confirm:
        raise HTTPException(status_code=400, detail="Live calls require explicit confirmation.")
    if not settings.bolna_configured:
        raise HTTPException(
            status_code=503,
            detail="Bolna is not configured. Add BOLNA_API_KEY and BOLNA_AGENT_ID, or use the simulator.",
        )
    journey = db.scalar(
        select(Journey).options(joinedload(Journey.passenger)).where(Journey.id == body.journey_id)
    )
    if not journey:
        raise HTTPException(status_code=404, detail="Journey not found")
    passenger = journey.passenger
    if journey.status != "completed":
        raise HTTPException(status_code=400, detail="Only completed journeys can be called.")
    if passenger.consent_status != "granted":
        raise HTTPException(status_code=409, detail="Passenger has not consented to feedback calls.")

    phone = body.phone_number or settings.test_phone_number
    if not phone:
        raise HTTPException(
            status_code=400,
            detail="A real test phone number is required. Seeded passenger numbers are never dialled.",
        )
    if settings.demo_mode:
        if not settings.test_phone_number:
            raise HTTPException(
                status_code=400,
                detail="Live demo calling is locked until TEST_PHONE_NUMBER is configured.",
            )
        if phone != settings.test_phone_number:
            raise HTTPException(
                status_code=403,
                detail="Only the configured TEST_PHONE_NUMBER can be called from this demo.",
            )
    demo_number = db.scalar(
        select(Passenger).where(Passenger.phone_e164 == phone, Passenger.is_demo_number.is_(True))
    )
    if demo_number:
        raise HTTPException(status_code=400, detail="Demo passenger numbers cannot be dialled. Use a real test number.")
    language = body.language or passenger.preferred_language

    try:
        call = place_live_call(
            db,
            journey=journey,
            passenger=passenger,
            phone_number=phone,
            language=language,
        )
    except BolnaError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    loaded = db.scalar(_call_query().where(Call.id == call.id))
    if not loaded:
        raise HTTPException(status_code=500, detail="Live call was created but could not be loaded.")
    return {
        "call": serialize_call_detail(loaded),
        "message": "Bolna accepted the live call. The test number should ring shortly.",
        "created_at": iso_utc(utcnow()),
    }
