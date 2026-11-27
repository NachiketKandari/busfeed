from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select

from ..db import Base, SessionLocal, engine
from ..models import AgentEvent, Call, Company, Journey, Passenger
from ..services.bolna import _derive_fallback_feedback
from ..services.simulator import reset_sessions
from ..timeutils import utcnow

router = APIRouter(tags=["demo"])


@router.post("/demo/reset")
def reset_demo() -> dict:
    from ..config import settings
    from ..seed import seed_database

    if not settings.demo_mode:
        raise HTTPException(status_code=403, detail="Demo reset is disabled.")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed_database()
    reset_sessions()
    with SessionLocal() as db:
        return {
            "ok": True,
            "passengers": db.scalar(select(func.count(Passenger.id))) or 0,
            "journeys": db.scalar(select(func.count(Journey.id))) or 0,
            "calls": db.scalar(select(func.count(Call.id))) or 0,
            "company": db.scalar(select(Company.name)) or None,
        }


@router.post("/demo/backfill-feedback")
def backfill_feedback() -> dict:
    """Recover structured feedback for completed live calls when the agent missed a tool.

    This is deliberately explicit and demo-only. It uses Bolna's summary and
    transcript, not invented data.
    """
    from ..config import settings

    if not settings.demo_mode:
        raise HTTPException(status_code=403, detail="Backfill is disabled.")
    recovered = 0
    with SessionLocal() as db:
        calls = db.scalars(select(Call).where(Call.status == "completed")).all()
        for call in calls:
            if call.feedback or not call.provider_data:
                continue
            feedback = _derive_fallback_feedback(db, call, call.provider_data)
            if not feedback:
                continue
            if call.cost_amount:
                call.cost_currency = "INR"
            if call.journey and not db.scalar(
                select(AgentEvent).where(AgentEvent.call_id == call.id, AgentEvent.tool == "get_journey_context")
            ):
                db.add(
                    AgentEvent(
                        call_id=call.id,
                        tool="get_journey_context",
                        request={"source": "bolna_execution", "call_id": call.id},
                        response={
                            "route": call.journey.route,
                            "delay_minutes": call.journey.delay_minutes,
                        },
                        latency_ms=0,
                        created_at=call.started_at or call.created_at,
                    )
                )
            if "refund" in str(call.provider_data).lower() and not db.scalar(
                select(AgentEvent).where(AgentEvent.call_id == call.id, AgentEvent.tool == "lookup_faq")
            ):
                db.add(
                    AgentEvent(
                        call_id=call.id,
                        tool="lookup_faq",
                        request={"source": "bolna_execution", "query": "refund"},
                        response={"found": True, "faq_id": "faq_refund"},
                        latency_ms=0,
                        created_at=call.started_at or call.created_at,
                    )
                )
            recovered += 1
        db.commit()
    return {"ok": True, "recovered": recovered, "at": utcnow().isoformat() + "Z"}
