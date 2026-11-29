from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from ..models import Passenger
from ..timeutils import as_ist, mask_phone, utcnow
from .enums import Language, StopEventType, StopStatus, TripStatus
from .models import (
    Alert,
    CallAttempt,
    CallAttemptTurn,
    CallControl,
    CallFeedback,
    CallJob,
    Issue,
    IssueNote,
    ManifestPassenger,
    Route,
    RouteStop,
    StopEvent,
    StoredWebhook,
    ToolEvent,
    Trip,
    TripStop,
    WorkerHeartbeat,
)
from .schemas import SeedPassengerReport, SeedReport, SeedStopReport

ROUTE_ID = "rte_demo_001"
TRIP_ID = "trp_demo_001"
ROUTE_NAME = "Pune → Mumbai"
ROUTE_CODE = "PUNE-BOM-01"
SERVICE_NAME = "Deccan Voyager"
BUS_NUMBER = "MH-12-PQ-4821"
CONDUCTOR_NAME = "Suresh Pawar"

# (name, minutes after departure from the first stop)
STOPS: tuple[tuple[str, int], ...] = (
    ("Pune Station", 0),
    ("Wakad", 50),
    ("Hinjewadi", 70),
    ("Talegaon", 100),
    ("Lonavala", 125),
    ("Khandala", 140),
    ("Vashi", 185),
    ("Dadar", 215),
    ("Mumbai Central", 235),
)
# The seeded bus left 45 minutes ago.
DEPARTED_MINUTES_AGO = 45


@dataclass(frozen=True)
class PassengerSeed:
    key: str
    name: str
    phone: str
    language: Language
    seat: str
    destination_index: int


PASSENGERS: tuple[PassengerSeed, ...] = (
    PassengerSeed("live_001", "Riya Kulkarni", "+910000000001", Language.HI, "1A", 1),
    PassengerSeed("live_002", "Aman Verma", "+910000000002", Language.EN, "1B", 7),
    PassengerSeed("demo_001", "Isha Kulkarni", "+910000000101", Language.MR, "2A", 2),
    PassengerSeed("demo_002", "Rohan Mehta", "+910000000102", Language.EN, "2B", 3),
    PassengerSeed("demo_003", "Kabir Shaikh", "+910000000103", Language.HI, "3A", 4),
    PassengerSeed("demo_004", "Meera Joshi", "+910000000104", Language.MR, "3B", 5),
    PassengerSeed("demo_005", "Aditya Patil", "+910000000105", Language.MR, "4A", 6),
    PassengerSeed("demo_006", "Sara Khan", "+910000000106", Language.HI, "4B", 7),
    PassengerSeed("demo_007", "Vivaan Rao", "+910000000107", Language.EN, "5A", 8),
    PassengerSeed("demo_008", "Nisha Pawar", "+910000000108", Language.MR, "5B", 8),
)

SEED_PASSENGER_IDS = tuple(f"psg_{item.key}" for item in PASSENGERS)


def _reset(db: Session) -> None:
    """Remove only clean-subset rows; legacy demo data is untouched."""
    for model in (
        StoredWebhook,
        ToolEvent,
        CallAttemptTurn,
        CallFeedback,
        IssueNote,
        Issue,
        Alert,
        CallAttempt,
        CallJob,
        StopEvent,
        ManifestPassenger,
        TripStop,
        Trip,
        RouteStop,
        Route,
        WorkerHeartbeat,
    ):
        db.execute(delete(model).execution_options(synchronize_session=False))
    db.execute(
        delete(Passenger)
        .where(Passenger.id.in_(SEED_PASSENGER_IDS))
        .execution_options(synchronize_session=False)
    )
    db.flush()
    # Bulk deletes bypass the ORM identity map; clear it before recreating
    # rows with the same primary keys.
    db.expunge_all()


def _ensure_call_control(db: Session, now) -> CallControl:
    control = db.get(CallControl, "default")
    if control is None:
        control = CallControl(
            id="default",
            calls_paused=False,
            paused_reason=None,
            paused_at=None,
        )
        db.add(control)
        db.flush()
    return control


def _create(db: Session) -> None:
    now = utcnow()
    service_date = as_ist(now).date()
    departure = now - timedelta(minutes=DEPARTED_MINUTES_AGO)

    _ensure_call_control(db, now)

    route = Route(
        id=ROUTE_ID,
        code=ROUTE_CODE,
        name=ROUTE_NAME,
        origin="Pune",
        destination="Mumbai",
        service_name=SERVICE_NAME,
    )
    db.add(route)

    route_stops: list[RouteStop] = []
    for index, (name, offset) in enumerate(STOPS, start=1):
        route_stops.append(
            RouteStop(
                id=f"rst_demo_001_{index:02d}",
                route=route,
                sequence=index,
                name=name,
                offset_minutes=offset,
            )
        )
    db.add_all(route_stops)

    trip = Trip(
        id=TRIP_ID,
        route_id=route.id,
        route_name=route.name,
        route_code=route.code,
        service_name=route.service_name,
        bus_number=BUS_NUMBER,
        conductor_name=CONDUCTOR_NAME,
        conductor_phone_e164=None,
        service_date=service_date,
        scheduled_start_at=departure,
        actual_start_at=departure,
        status=TripStatus.IN_PROGRESS,
    )
    db.add(trip)

    stops: list[TripStop] = []
    for index, (name, offset) in enumerate(STOPS, start=1):
        scheduled = departure + timedelta(minutes=offset)
        arrived = scheduled if index == 1 else None
        stops.append(
            TripStop(
                id=f"stp_demo_001_{index:02d}",
                trip=trip,
                sequence=index,
                name=name,
                scheduled_arrival_at=scheduled,
                actual_arrival_at=arrived,
                departed_at=(scheduled + timedelta(minutes=2)) if index == 1 else None,
                status=StopStatus.DEPARTED if index == 1 else StopStatus.PENDING,
            )
        )
    db.add_all(stops)

    manifest: list[ManifestPassenger] = []
    for index, item in enumerate(PASSENGERS, start=1):
        passenger = Passenger(
            id=f"psg_{item.key}",
            name=item.name,
            phone_e164=item.phone,
            preferred_language=item.language.value,
            consent_status="granted",
        )
        db.add(passenger)
        manifest.append(
            ManifestPassenger(
                id=f"mfp_demo_001_{index:02d}",
                trip=trip,
                passenger=passenger,
                destination_stop=stops[item.destination_index],
                seat=item.seat,
                language=item.language,
            )
        )
    db.add_all(manifest)

    db.add(
        StopEvent(
            id="evt_demo_001_01",
            trip=trip,
            stop=stops[0],
            event_type=StopEventType.DEPARTURE,
            note="Departed Pune Station",
            created_by=CONDUCTOR_NAME,
            created_at=departure + timedelta(minutes=2),
        )
    )
    db.flush()


def _report(db: Session, *, created: bool, message: str) -> SeedReport:
    trip = db.scalar(
        select(Trip)
        .where(Trip.id == TRIP_ID)
        .options(
            selectinload(Trip.stops),
            selectinload(Trip.manifest).selectinload(ManifestPassenger.passenger),
            selectinload(Trip.manifest).selectinload(
                ManifestPassenger.destination_stop
            ),
        )
    )
    if trip is None:
        raise RuntimeError("Clean-subset trip is missing after seed.")
    if len(trip.stops) != len(STOPS) or len(trip.manifest) != len(PASSENGERS):
        raise RuntimeError("Clean-subset seed is partial; rerun with --reset.")

    control = db.get(CallControl, "default")
    passengers = sorted(trip.manifest, key=lambda row: row.seat)

    return SeedReport(
        trip_id=trip.id,
        route=trip.route_name,
        service=trip.service_name,
        bus_number=trip.bus_number,
        conductor=trip.conductor_name,
        service_date=trip.service_date,
        status=trip.status,
        created=created,
        message=message,
        calls_paused=control.calls_paused if control else True,
        stops=[
            SeedStopReport(
                sequence=stop.sequence,
                name=stop.name,
                scheduled_arrival_at=stop.scheduled_arrival_at,
                actual_arrival_at=stop.actual_arrival_at,
                status=stop.status,
            )
            for stop in trip.stops
        ],
        passengers=[
            SeedPassengerReport(
                seat=row.seat,
                name=row.passenger.name,
                phone_masked=mask_phone(row.passenger.phone_e164),
                language=row.language,
                destination_stop=row.destination_stop.name,
                consent=row.passenger.consent_status,
            )
            for row in passengers
        ],
    )


def seed_clean_subset(db: Session, *, reset: bool = False) -> SeedReport:
    """Create the sample route and trip. The caller owns the transaction."""
    if reset:
        _reset(db)

    existing = db.scalar(select(Trip.id).where(Trip.id == TRIP_ID))
    if existing is not None:
        return _report(db, created=False, message="Sample trip already exists.")

    _create(db)
    return _report(db, created=True, message="Sample trip created.")
