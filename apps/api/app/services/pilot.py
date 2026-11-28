from __future__ import annotations

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..domain.enums import CallJobStatus
from ..domain.models import CallJob, PilotAllowlist, PilotControl
from ..domain.schemas import PilotStatusOut
from ..models import Passenger
from ..timeutils import utcnow


def get_control(db: Session) -> PilotControl | None:
    return db.get(PilotControl, "default")


def calls_paused(db: Session) -> bool:
    control = get_control(db)
    return True if control is None else control.calls_paused


def pilot_status(db: Session) -> PilotStatusOut:
    control = get_control(db)
    allowlist_entries = (
        db.scalar(
            select(func.count(PilotAllowlist.id)).where(PilotAllowlist.active.is_(True))
        )
        or 0
    )
    live_testers = (
        db.scalar(
            select(func.count(Passenger.id)).where(Passenger.is_live_tester.is_(True))
        )
        or 0
    )
    return PilotStatusOut(
        calls_paused=True if control is None else control.calls_paused,
        reason=control.paused_reason if control else None,
        updated_at=control.updated_at if control else None,
        allowlist_entries=int(allowlist_entries),
        live_testers=int(live_testers),
    )


def pause_calls(db: Session, reason: str | None = None) -> PilotStatusOut:
    control = get_control(db)
    now = utcnow()
    if control is None:
        control = PilotControl(id="default", calls_paused=True)
        db.add(control)
    control.calls_paused = True
    control.paused_reason = (reason or "").strip() or "Calls paused by operator"
    control.paused_at = now
    control.updated_at = now
    db.execute(
        update(CallJob)
        .where(CallJob.status.in_((CallJobStatus.SCHEDULED, CallJobStatus.QUEUED)))
        .values(
            status=CallJobStatus.CANCELLED,
            last_error="Kill switch: calls paused",
        )
    )
    db.commit()
    return pilot_status(db)


def resume_calls(db: Session) -> PilotStatusOut:
    control = get_control(db)
    now = utcnow()
    if control is None:
        control = PilotControl(id="default", calls_paused=False)
        db.add(control)
    control.calls_paused = False
    control.paused_reason = None
    control.paused_at = None
    control.updated_at = now
    db.commit()
    return pilot_status(db)
