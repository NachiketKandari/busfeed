from __future__ import annotations

import secrets
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..config import settings
from ..domain.agent_schemas import (
    AgentContextOut,
    AgentContextRequest,
    AgentToolResult,
    PilotFeedbackRequest,
    SafetyFlagRequest,
    StopMismatchRequest,
)
from ..models import AgentEvent, Call, Company, Complaint, Feedback, Journey, Passenger
from ..schemas import (
    ComplaintToolRequest,
    FaqRequest,
    FeedbackToolRequest,
    JourneyContextRequest,
)
from ..serializers import serialize_company, serialize_passenger_min
from ..services import live_agent as live_agent_service
from ..services.faq import find_faq
from ..timeutils import iso_utc
from .deps import DbSession

router = APIRouter(prefix="/agent/tools", tags=["agent tools"])


def require_agent_token(
    x_agent_token: Annotated[str | None, Header(alias="X-Agent-Token")] = None,
) -> None:
    if not settings.agent_tool_token:
        return
    if not x_agent_token or not secrets.compare_digest(
        x_agent_token, settings.agent_tool_token
    ):
        raise HTTPException(status_code=401, detail="Invalid agent tool token.")


def require_pilot_agent_token(
    x_agent_token: Annotated[str | None, Header(alias="X-Agent-Token")] = None,
) -> None:
    """Clean-schema pilot tools: a missing token is a configuration error."""
    if not settings.agent_tool_token:
        raise HTTPException(
            status_code=503,
            detail="AGENT_TOOL_TOKEN must be configured for pilot agent tools.",
        )
    if not x_agent_token or not secrets.compare_digest(
        x_agent_token, settings.agent_tool_token
    ):
        raise HTTPException(status_code=401, detail="Invalid agent tool token.")


def _load_call(db: Session, call_id: str) -> Call:
    call = db.scalar(
        select(Call)
        .options(
            joinedload(Call.passenger),
            joinedload(Call.journey),
            joinedload(Call.feedback),
            joinedload(Call.complaint),
        )
        .where(Call.id == call_id)
    )
    if not call:
        raise HTTPException(status_code=404, detail="Call not found")
    return call


@router.post("/journey-context", dependencies=[Depends(require_agent_token)])
def journey_context(body: JourneyContextRequest, db: DbSession) -> dict:
    call = None
    journey = None
    passenger = None
    if body.call_id:
        call = _load_call(db, body.call_id)
        journey = call.journey
        passenger = call.passenger
    elif body.journey_id:
        journey = db.scalar(
            select(Journey)
            .options(joinedload(Journey.passenger))
            .where(Journey.id == body.journey_id)
        )
        passenger = journey.passenger if journey else None
    elif body.phone:
        passenger = db.scalar(
            select(Passenger).where(Passenger.phone_e164 == body.phone)
        )
        if passenger:
            journey = db.scalar(
                select(Journey)
                .where(Journey.passenger_id == passenger.id)
                .order_by(Journey.completed_at.desc())
            )
    if not journey or not passenger:
        raise HTTPException(status_code=404, detail="Journey or passenger not found")

    company = db.scalar(select(Company).limit(1))
    response = {
        "call_id": call.id if call else None,
        "passenger": serialize_passenger_min(passenger),
        "journey": {
            "id": journey.id,
            "route": journey.route,
            "origin": journey.origin,
            "destination": journey.destination,
            "service_name": journey.service_name,
            "bus_number": journey.bus_number,
            "seat": journey.seat,
            "completed_at": iso_utc(journey.completed_at),
            "delay_minutes": journey.delay_minutes,
        },
        "company": serialize_company(company),
        "consent": {
            "status": passenger.consent_status,
            "can_call": passenger.consent_status == "granted",
        },
    }
    if call and not db.scalar(
        select(AgentEvent).where(
            AgentEvent.call_id == call.id, AgentEvent.tool == "get_journey_context"
        )
    ):
        db.add(
            AgentEvent(
                call_id=call.id,
                tool="get_journey_context",
                request={"call_id": call.id},
                response={
                    "route": journey.route,
                    "delay_minutes": journey.delay_minutes,
                },
                latency_ms=0,
                created_at=call.started_at or call.created_at,
            )
        )
        db.commit()
    return response


@router.post("/faq", dependencies=[Depends(require_agent_token)])
def faq_tool(body: FaqRequest, db: DbSession) -> dict:
    result = find_faq(db, body.query, body.language)
    if not result:
        fallback = {
            "en": "I don't have that detail with me. I can ask our support team to follow up.",
            "hi": "यह detail मेरे पास नहीं है, but मैं support team से follow-up करा दूँगी.",
            "mr": "ही detail माझ्याकडे नाही, पण मी support team कडून follow-up करते.",
        }[body.language]
        return {"found": False, "answer": fallback, "query": body.query}
    return {"found": True, **result}


@router.post("/record-feedback", dependencies=[Depends(require_agent_token)])
def record_feedback(body: FeedbackToolRequest, db: DbSession) -> dict:
    call = _load_call(db, body.call_id)
    feedback = call.feedback
    if not feedback:
        feedback = Feedback(id=f"fb_{call.id}", call_id=call.id)
        db.add(feedback)
    for key, value in body.model_dump(exclude_unset=True, exclude={"call_id"}).items():
        setattr(feedback, key, value)
    if feedback.would_recommend is None and feedback.overall_rating is not None:
        feedback.would_recommend = feedback.overall_rating >= 4
    if feedback.overall_rating is not None:
        call.sentiment = (
            "positive"
            if feedback.overall_rating >= 4
            else ("neutral" if feedback.overall_rating == 3 else "negative")
        )
    if not db.scalar(
        select(AgentEvent).where(
            AgentEvent.call_id == call.id, AgentEvent.tool == "record_feedback"
        )
    ):
        db.add(
            AgentEvent(
                call_id=call.id,
                tool="record_feedback",
                request=body.model_dump(exclude_none=True),
                response={"saved": True},
                latency_ms=0,
            )
        )
    db.commit()
    return {
        "saved": True,
        "call_id": call.id,
        "overall_rating": feedback.overall_rating,
    }


@router.post("/flag-complaint", dependencies=[Depends(require_agent_token)])
def flag_complaint(body: ComplaintToolRequest, db: DbSession) -> dict:
    call = _load_call(db, body.call_id)
    complaint = call.complaint
    if not complaint:
        complaint = Complaint(
            id=f"compl_{call.id}", call_id=call.id, category=body.category
        )
        db.add(complaint)
    complaint.category = body.category
    complaint.description = body.description
    complaint.severity = body.severity
    complaint.follow_up_requested = body.follow_up_requested
    complaint.status = complaint.status or "open"
    if not db.scalar(
        select(AgentEvent).where(
            AgentEvent.call_id == call.id, AgentEvent.tool == "flag_complaint"
        )
    ):
        db.add(
            AgentEvent(
                call_id=call.id,
                tool="flag_complaint",
                request=body.model_dump(exclude_none=True),
                response={"saved": True},
                latency_ms=0,
            )
        )
    db.commit()
    return {"saved": True, "complaint_id": complaint.id, "call_id": call.id}


@router.post(
    "/pilot/trip-context",
    dependencies=[Depends(require_pilot_agent_token)],
    response_model=AgentContextOut,
)
def pilot_trip_context(body: AgentContextRequest, db: DbSession) -> AgentContextOut:
    return live_agent_service.trip_context(db, body.call_attempt_id)


@router.post(
    "/pilot/record-feedback",
    dependencies=[Depends(require_pilot_agent_token)],
    response_model=AgentToolResult,
)
def pilot_record_feedback(body: PilotFeedbackRequest, db: DbSession) -> AgentToolResult:
    return live_agent_service.record_feedback(db, body)


@router.post(
    "/pilot/flag-stop-mismatch",
    dependencies=[Depends(require_pilot_agent_token)],
    response_model=AgentToolResult,
)
def pilot_flag_stop_mismatch(
    body: StopMismatchRequest, db: DbSession
) -> AgentToolResult:
    return live_agent_service.flag_stop_mismatch(db, body)


@router.post(
    "/pilot/flag-safety",
    dependencies=[Depends(require_pilot_agent_token)],
    response_model=AgentToolResult,
)
def pilot_flag_safety(body: SafetyFlagRequest, db: DbSession) -> AgentToolResult:
    return live_agent_service.flag_safety(db, body)
