from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..domain.enums import TripStatus
from ..domain.errors import ConflictError, NotFoundError
from ..domain.models import Route, RouteStop, Trip, TripStop
from ..domain.ops_schemas import RouteCreate, RouteOut, RouteStopOut, TripCreate
from ..logging import get_logger
from ..timeutils import IST
from .audit import OPS_ACTOR
from .audit import record as record_audit

logger = get_logger("routes")


def _route_out(route: Route, trips_count: int) -> RouteOut:
    return RouteOut(
        id=route.id,
        code=route.code,
        name=route.name,
        origin=route.origin,
        destination=route.destination,
        service_name=route.service_name,
        stops=[
            RouteStopOut(
                id=stop.id,
                sequence=stop.sequence,
                name=stop.name,
                offset_minutes=stop.offset_minutes,
            )
            for stop in route.stops
        ],
        trips_count=trips_count,
    )


def _trip_counts(db: Session, route_ids: list[str]) -> dict[str, int]:
    if not route_ids:
        return {}
    rows = db.execute(
        select(Trip.route_id, func.count(Trip.id))
        .where(Trip.route_id.in_(route_ids))
        .group_by(Trip.route_id)
    ).all()
    return {route_id: int(count) for route_id, count in rows if route_id}


def list_routes(db: Session) -> list[RouteOut]:
    routes = list(
        db.scalars(
            select(Route).options(selectinload(Route.stops)).order_by(Route.code)
        ).all()
    )
    counts = _trip_counts(db, [route.id for route in routes])
    return [_route_out(route, counts.get(route.id, 0)) for route in routes]


def route_detail(db: Session, route_id: str) -> RouteOut:
    route = db.scalar(
        select(Route).where(Route.id == route_id).options(selectinload(Route.stops))
    )
    if route is None:
        raise NotFoundError("Route not found.")
    return _route_out(route, _trip_counts(db, [route.id]).get(route.id, 0))


def create_route(db: Session, payload: RouteCreate) -> RouteOut:
    code = payload.code.strip().upper()
    if db.scalar(select(Route.id).where(Route.code == code)):
        raise ConflictError(f"A route with code {code} already exists.")

    names = [stop.name.strip().lower() for stop in payload.stops]
    if len(set(names)) != len(names):
        raise ConflictError("Stop names must be unique within a route.")
    offsets = [stop.offset_minutes for stop in payload.stops]
    if offsets != sorted(offsets):
        raise ConflictError("Stop offsets must increase along the route.")

    route = Route(
        id=f"rte_{uuid4().hex}",
        code=code,
        name=payload.name,
        origin=payload.origin,
        destination=payload.destination,
        service_name=payload.service_name,
    )
    db.add(route)
    db.flush()
    for sequence, stop in enumerate(payload.stops, start=1):
        db.add(
            RouteStop(
                id=f"rst_{uuid4().hex}",
                route_id=route.id,
                sequence=sequence,
                name=stop.name,
                offset_minutes=stop.offset_minutes,
            )
        )
    db.commit()
    logger.info("route created code=%s stops=%s", route.code, len(route.stops))
    return route_detail(db, route.id)


def create_trip(db: Session, payload: TripCreate) -> Trip:
    route = db.scalar(
        select(Route)
        .where(Route.id == payload.route_id)
        .options(selectinload(Route.stops))
    )
    if route is None:
        raise NotFoundError("Route not found.")
    if not route.stops:
        raise ConflictError("This route has no stops yet; add stops before scheduling.")

    bus_number = payload.bus_number.strip().upper()
    if db.scalar(
        select(Trip.id).where(
            Trip.route_id == route.id,
            Trip.service_date == payload.service_date,
            Trip.bus_number == bus_number,
        )
    ):
        raise ConflictError("This bus is already scheduled on that route and date.")

    departure_ist = datetime.combine(
        payload.service_date, payload.departure, tzinfo=IST
    )
    departure_utc = departure_ist.astimezone(UTC).replace(tzinfo=None)

    trip = Trip(
        id=f"trp_{uuid4().hex}",
        route_id=route.id,
        route_name=route.name,
        route_code=route.code,
        service_name=route.service_name,
        bus_number=bus_number,
        conductor_name=payload.conductor_name,
        conductor_phone_e164=payload.conductor_phone,
        service_date=payload.service_date,
        scheduled_start_at=departure_utc,
        status=TripStatus.SCHEDULED,
    )
    db.add(trip)
    db.flush()
    for stop in route.stops:
        db.add(
            TripStop(
                id=f"stp_{uuid4().hex}",
                trip_id=trip.id,
                sequence=stop.sequence,
                name=stop.name,
                scheduled_arrival_at=departure_utc
                + timedelta(minutes=stop.offset_minutes),
            )
        )
    record_audit(
        db,
        trip_id=trip.id,
        action="trip.created",
        actor=OPS_ACTOR,
        summary=(
            f"{OPS_ACTOR} scheduled {route.name} on "
            f"{payload.service_date.isoformat()} at {payload.departure.strftime('%H:%M')}"
        ),
        details={
            "route_id": route.id,
            "bus_number": bus_number,
            "conductor": payload.conductor_name,
        },
    )
    db.commit()
    logger.info(
        "trip scheduled trip=%s route=%s bus=%s date=%s",
        trip.id,
        route.code,
        bus_number,
        payload.service_date.isoformat(),
    )
    return trip
