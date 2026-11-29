from __future__ import annotations

from fastapi import APIRouter

from ..domain.schemas import CallControlOut, CallPauseRequest
from ..services import call_controls
from .deps import DbSession

router = APIRouter(tags=["call controls"])


@router.get("/call-controls", response_model=CallControlOut)
def status(db: DbSession) -> CallControlOut:
    return call_controls.control_status(db)


@router.post("/call-controls/pause", response_model=CallControlOut)
def pause(
    db: DbSession,
    payload: CallPauseRequest | None = None,
) -> CallControlOut:
    return call_controls.pause_calls(db, payload.reason if payload else None)


@router.post("/call-controls/resume", response_model=CallControlOut)
def resume(db: DbSession) -> CallControlOut:
    return call_controls.resume_calls(db)
