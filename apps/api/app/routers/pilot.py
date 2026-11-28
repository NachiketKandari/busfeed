from __future__ import annotations

from fastapi import APIRouter

from ..domain.schemas import PilotPauseRequest, PilotStatusOut
from ..services import pilot as pilot_service
from .deps import DbSession

router = APIRouter(tags=["pilot"])


@router.get("/pilot/status", response_model=PilotStatusOut)
def status(db: DbSession) -> PilotStatusOut:
    return pilot_service.pilot_status(db)


@router.post("/pilot/pause", response_model=PilotStatusOut)
def pause(
    db: DbSession,
    payload: PilotPauseRequest | None = None,
) -> PilotStatusOut:
    return pilot_service.pause_calls(db, payload.reason if payload else None)


@router.post("/pilot/resume", response_model=PilotStatusOut)
def resume(db: DbSession) -> PilotStatusOut:
    return pilot_service.resume_calls(db)
