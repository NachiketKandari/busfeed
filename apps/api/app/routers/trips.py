from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

from ..domain.enums import TripStatus
from ..domain.ops_schemas import OpsTripDetailOut, OpsTripListItemOut
from ..services import ops as ops_service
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
