from __future__ import annotations

from fastapi import APIRouter, Query

from ..domain.enums import CallJobStatus
from ..domain.schemas import CallJobCancelRequest, CallJobOut
from ..services import call_jobs as call_jobs_service
from .deps import DbSession

router = APIRouter(tags=["call-jobs"])


@router.get("/call-jobs", response_model=list[CallJobOut])
def list_jobs(
    db: DbSession,
    trip_id: str | None = None,
    status: CallJobStatus | None = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[CallJobOut]:
    return call_jobs_service.list_call_jobs(
        db,
        trip_id=trip_id,
        status=status,
        limit=limit,
    )


@router.post("/call-jobs/{job_id}/cancel", response_model=CallJobOut)
def cancel(
    job_id: str,
    db: DbSession,
    payload: CallJobCancelRequest | None = None,
) -> CallJobOut:
    reason = payload.reason if payload else "Cancelled by operator"
    return call_jobs_service.cancel_job(db, job_id, reason=reason)


@router.post("/call-jobs/{job_id}/reschedule-now", response_model=CallJobOut)
def reschedule_now(job_id: str, db: DbSession) -> CallJobOut:
    """Override the arrival timer and dial on the next worker pass."""
    return call_jobs_service.reschedule_now(db, job_id)
