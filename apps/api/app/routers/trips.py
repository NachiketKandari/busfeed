from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

from ..domain.enums import TripStatus
from ..domain.ops_schemas import (
    OpsAuditEventOut,
    OpsCallNowResult,
    OpsManifestCreate,
    OpsManifestCreateResult,
    OpsStopUndoResult,
    OpsTripDetailOut,
    OpsTripListItemOut,
    OpsTripStatusUpdate,
    OpsTripStatusUpdateResult,
    TripCreate,
)
from ..services import ops as ops_service
from ..services import routes as routes_service
from .deps import DbSession

router = APIRouter(tags=["trips"])


@router.get("/trips", response_model=list[OpsTripListItemOut])
def list_trips(
    db: DbSession,
    status: TripStatus | None = None,
    service_date: date | None = None,
    q: str | None = Query(default=None, min_length=1, max_length=120),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[OpsTripListItemOut]:
    return ops_service.list_trips(
        db,
        status=status,
        service_date=service_date,
        q=q,
        limit=limit,
    )


@router.get("/trips/{trip_id}", response_model=OpsTripDetailOut)
def trip_detail(trip_id: str, db: DbSession) -> OpsTripDetailOut:
    return ops_service.trip_detail(db, trip_id)


@router.post("/trips", response_model=OpsTripDetailOut, status_code=201)
def create_trip(payload: TripCreate, db: DbSession) -> OpsTripDetailOut:
    trip = routes_service.create_trip(db, payload)
    return ops_service.trip_detail(db, trip.id)


@router.patch(
    "/trips/{trip_id}/status",
    response_model=OpsTripStatusUpdateResult,
)
def update_trip_status(
    trip_id: str, payload: OpsTripStatusUpdate, db: DbSession
) -> OpsTripStatusUpdateResult:
    return ops_service.update_trip_status(db, trip_id, payload)


@router.post(
    "/trips/{trip_id}/stops/{stop_id}/undo-arrival",
    response_model=OpsStopUndoResult,
)
def undo_trip_stop_arrival(
    trip_id: str, stop_id: str, db: DbSession
) -> OpsStopUndoResult:
    return ops_service.undo_stop_arrival(db, trip_id, stop_id)


@router.get("/trips/{trip_id}/audit", response_model=list[OpsAuditEventOut])
def trip_audit(
    trip_id: str,
    db: DbSession,
    action: str | None = Query(default=None, max_length=64),
    q: str | None = Query(default=None, min_length=1, max_length=120),
    limit: int = Query(default=200, ge=1, le=500),
) -> list[OpsAuditEventOut]:
    return ops_service.trip_audit(
        db, trip_id, action=action, q=q, limit=limit
    )


@router.post(
    "/trips/{trip_id}/manifest",
    response_model=OpsManifestCreateResult,
    status_code=201,
)
def add_manifest_passenger(
    trip_id: str, payload: OpsManifestCreate, db: DbSession
) -> OpsManifestCreateResult:
    return ops_service.add_manifest_passenger(db, trip_id, payload)


@router.post(
    "/trips/{trip_id}/manifest/{manifest_id}/call-now",
    response_model=OpsCallNowResult,
)
def call_manifest_passenger_now(
    trip_id: str, manifest_id: str, db: DbSession
) -> OpsCallNowResult:
    return ops_service.call_manifest_passenger_now(db, trip_id, manifest_id)
