from __future__ import annotations

from sqlalchemy import update
from sqlalchemy.orm import Session

from ..domain.enums import CallJobStatus
from ..domain.models import CallControl, CallJob
from ..domain.schemas import CallControlOut
from ..logging import get_logger
from ..timeutils import utcnow

logger = get_logger("call_controls")


def get_control(db: Session) -> CallControl | None:
    return db.get(CallControl, "default")


def calls_paused(db: Session) -> bool:
    control = get_control(db)
    return True if control is None else control.calls_paused


def control_status(db: Session) -> CallControlOut:
    control = get_control(db)
    return CallControlOut(
        calls_paused=True if control is None else control.calls_paused,
        reason=control.paused_reason if control else None,
        updated_at=control.updated_at if control else None,
    )


def pause_calls(db: Session, reason: str | None = None) -> CallControlOut:
    control = get_control(db)
    now = utcnow()
    if control is None:
        control = CallControl(id="default", calls_paused=True)
        db.add(control)
    control.calls_paused = True
    control.paused_reason = (reason or "").strip() or "Calls paused by operator"
    control.paused_at = now
    control.updated_at = now
    result = db.execute(
        update(CallJob)
        .where(CallJob.status.in_((CallJobStatus.SCHEDULED, CallJobStatus.QUEUED)))
        .values(
            status=CallJobStatus.CANCELLED,
            last_error="Kill switch: calls paused",
        )
    )
    db.commit()
    logger.info(
        "calls paused reason=%s cancelled_jobs=%s",
        control.paused_reason,
        result.rowcount or 0,
    )
    return control_status(db)


def resume_calls(db: Session) -> CallControlOut:
    control = get_control(db)
    now = utcnow()
    if control is None:
        control = CallControl(id="default", calls_paused=False)
        db.add(control)
    control.calls_paused = False
    control.paused_reason = None
    control.paused_at = None
    control.updated_at = now
    db.commit()
    logger.info("calls resumed")
    return control_status(db)
