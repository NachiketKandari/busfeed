from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, UploadFile
from starlette.concurrency import run_in_threadpool

from ..config import settings
from ..domain.errors import DomainError, UpstreamError
from ..domain.schemas import (
    AlertAcknowledge,
    AlertCreate,
    ArrivalResult,
    ConductorAlertOut,
    ConductorTripListItemOut,
    ConductorTripOut,
    ExceptionCreate,
    ExceptionResult,
    TranscriptionOut,
    UndoArrivalResult,
)
from ..services import conductor as conductor_service
from ..services.transcription import TranscriptionError, transcribe_audio
from .deps import DbSession

router = APIRouter(tags=["conductor"])


@router.get("/conductor/trips/current", response_model=ConductorTripOut)
def current_trip(db: DbSession) -> ConductorTripOut:
    return conductor_service.current_trip_view(db)


@router.get("/conductor/trips", response_model=list[ConductorTripListItemOut])
def list_trips(db: DbSession) -> list[ConductorTripListItemOut]:
    return conductor_service.list_trip_views(db)


@router.get("/conductor/trips/{trip_id}", response_model=ConductorTripOut)
def get_trip(trip_id: str, db: DbSession) -> ConductorTripOut:
    return conductor_service.trip_view(db, trip_id)


@router.post(
    "/conductor/trips/{trip_id}/stops/{stop_id}/arrive",
    response_model=ArrivalResult,
)
def mark_stop_arrived(trip_id: str, stop_id: str, db: DbSession) -> ArrivalResult:
    return conductor_service.mark_arrival(db, trip_id, stop_id)


@router.post(
    "/conductor/trips/{trip_id}/stops/{stop_id}/undo-arrival",
    response_model=UndoArrivalResult,
)
def undo_stop_arrival(
    trip_id: str, stop_id: str, db: DbSession
) -> UndoArrivalResult:
    return conductor_service.undo_arrival(db, trip_id, stop_id)


@router.post(
    "/conductor/trips/{trip_id}/stops/{stop_id}/exceptions",
    response_model=ExceptionResult,
)
def create_stop_exception(
    trip_id: str,
    stop_id: str,
    payload: ExceptionCreate,
    db: DbSession,
) -> ExceptionResult:
    return conductor_service.add_exception(db, trip_id, stop_id, payload)


@router.post(
    "/conductor/trips/{trip_id}/alerts",
    response_model=ConductorAlertOut,
)
def create_conductor_alert(
    trip_id: str, payload: AlertCreate, db: DbSession
) -> ConductorAlertOut:
    return conductor_service.create_alert(db, trip_id, payload)


@router.post("/conductor/transcribe", response_model=TranscriptionOut)
async def transcribe_conductor_audio(
    file: Annotated[UploadFile, File()],
) -> TranscriptionOut:
    content_type = (file.content_type or "").lower()
    if not content_type.startswith("audio/"):
        raise DomainError("Upload an audio recording.")
    audio = await file.read(settings.transcription_max_bytes + 1)
    if not audio:
        raise DomainError("The recording was empty.")
    if len(audio) > settings.transcription_max_bytes:
        raise DomainError("That recording is too long.")
    try:
        result = await run_in_threadpool(transcribe_audio, audio, content_type)
    except TranscriptionError as exc:
        raise UpstreamError(str(exc)) from exc
    return TranscriptionOut(
        text=result.text,
        language=result.language,
        confidence=result.confidence,
        provider=result.provider,
    )


@router.post(
    "/conductor/alerts/{alert_id}/acknowledge",
    response_model=ConductorAlertOut,
)
def acknowledge_alert(
    alert_id: str,
    payload: AlertAcknowledge,
    db: DbSession,
) -> ConductorAlertOut:
    return conductor_service.acknowledge_alert(db, alert_id, payload)
