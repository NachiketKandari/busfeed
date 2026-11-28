from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..models import Passenger
from ..timeutils import as_ist, mask_phone, utcnow
from .enums import Language, StopEventType, StopStatus, TripStatus
from .models import (
    Alert,
    CallAttempt,
    CallAttemptTurn,
    CallFeedback,
    CallJob,
    Issue,
    IssueNote,
    ManifestPassenger,
    PilotAllowlist,
    PilotControl,
    StopEvent,
    StoredWebhook,
    ToolEvent,
    Trip,
    TripStop,
    WorkerHeartbeat,
)
from .phone import normalize_e164
from .schemas import SeedPassengerReport, SeedReport, SeedStopReport

TRIP_ID = "trp_demo_001"
ROUTE_NAME = "Pune → Mumbai"
ROUTE_CODE = "PUNE-BOM-01"
SERVICE_NAME = "Deccan Voyager"
BUS_NUMBER = "MH-12-PQ-4821"
CONDUCTOR_NAME = "Suresh Pawar"

# (name, minutes relative to seed time)
STOPS: tuple[tuple[str, int], ...] = (
    ("Pune Station", -45),
    ("Wakad", 5),
    ("Hinjewadi", 25),
    ("Talegaon", 55),
    ("Lonavala", 80),
    ("Khandala", 95),
    ("Vashi", 140),
    ("Dadar", 170),
    ("Mumbai Central", 190),
)


@dataclass(frozen=True)
class PassengerSeed:
    key: str
    name: str
    language: Language
    seat: str
    destination_index: int
    live_tester: bool


PASSENGERS: tuple[PassengerSeed, ...] = (
    PassengerSeed("live_001", "Riya Kulkarni", Language.HI, "1A", 1, True),
    PassengerSeed("live_002", "Aman Verma", Language.EN, "1B", 7, True),
    PassengerSeed("demo_001", "Isha Kulkarni", Language.MR, "2A", 2, False),
    PassengerSeed("demo_002", "Rohan Mehta", Language.EN, "2B", 3, False),
    PassengerSeed("demo_003", "Kabir Shaikh", Language.HI, "3A", 4, False),
    PassengerSeed("demo_004", "Meera Joshi", Language.MR, "3B", 5, False),
    PassengerSeed("demo_005", "Aditya Patil", Language.MR, "4A", 6, False),
    PassengerSeed("demo_006", "Sara Khan", Language.HI, "4B", 7, False),
    PassengerSeed("demo_007", "Vivaan Rao", Language.EN, "5A", 8, False),
    PassengerSeed("demo_008", "Nisha Pawar", Language.MR, "5B", 8, False),
)

SEED_PASSENGER_IDS = tuple(f"psg_{item.key}" for item in PASSENGERS)


def _configured_live_numbers() -> list[str]:
    numbers: list[str] = []
    for raw in settings.live_tester_number_list:
        normalized = normalize_e164(raw)
        if normalized and normalized not in numbers:
            numbers.append(normalized)
    return numbers


def _seed_phones(live_count: int) -> tuple[list[str], list[str]]:
    configured = _configured_live_numbers()
    live_phones = configured[:live_count]
    while len(live_phones) < live_count:
        live_phones.append(f"+910000000{len(live_phones) + 1:03d}")
    synthetic_phones = [f"+910000000{100 + index:03d}" for index in range(1, 9)]
    return live_phones, synthetic_phones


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
        PilotAllowlist,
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


def _ensure_pilot_control(db: Session, now) -> PilotControl:
    control = db.get(PilotControl, "default")
    if control is None:
        control = PilotControl(
            id="default",
            calls_paused=True,
            paused_reason="Awaiting live pilot configuration",
            paused_at=now,
        )
        db.add(control)
        db.flush()
    return control


def _ensure_allowlist(db: Session, live_phones: list[str]) -> None:
    for index, phone in enumerate(live_phones, start=1):
        existing = db.scalar(
            select(PilotAllowlist).where(PilotAllowlist.phone_e164 == phone)
        )
        if existing is None:
            db.add(
                PilotAllowlist(
                    id=f"alw_{index:02d}",
                    label=f"Private live tester {index}",
                    phone_e164=phone,
                    active=True,
                    notes="Private pilot allowlist",
                )
            )
    db.flush()


def _create(db: Session) -> None:
    now = utcnow()
    service_date = as_ist(now).date()
    scheduled_start = now + timedelta(minutes=STOPS[0][1])

    live_count = sum(1 for item in PASSENGERS if item.live_tester)
    live_phones, synthetic_phones = _seed_phones(live_count)
    _ensure_pilot_control(db, now)
    # Placeholder numbers exist only to keep the manifest complete. Never
    # allowlist them; only numbers explicitly configured by the operator.
    _ensure_allowlist(db, _configured_live_numbers())

    trip = Trip(
        id=TRIP_ID,
        route_name=ROUTE_NAME,
        route_code=ROUTE_CODE,
        service_name=SERVICE_NAME,
        bus_number=BUS_NUMBER,
        conductor_name=CONDUCTOR_NAME,
        conductor_phone_e164=None,
        service_date=service_date,
        scheduled_start_at=scheduled_start,
        actual_start_at=scheduled_start,
        status=TripStatus.IN_PROGRESS,
    )
    db.add(trip)

    stops: list[TripStop] = []
    for index, (name, offset) in enumerate(STOPS, start=1):
        scheduled = now + timedelta(minutes=offset)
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

    live_index = 0
    synthetic_index = 0
    manifest: list[ManifestPassenger] = []
    for index, item in enumerate(PASSENGERS, start=1):
        if item.live_tester:
            phone = live_phones[live_index]
            live_index += 1
        else:
            phone = synthetic_phones[synthetic_index]
            synthetic_index += 1
        passenger = Passenger(
            id=f"psg_{item.key}",
            name=item.name,
            phone_e164=phone,
            is_demo_number=not item.live_tester,
            is_live_tester=item.live_tester,
            preferred_language=item.language.value,
            consent_status="internal_test" if item.live_tester else "synthetic",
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
            created_at=now + timedelta(minutes=STOPS[0][1] + 2),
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

    allowlist = set(
        db.scalars(
            select(PilotAllowlist.phone_e164).where(PilotAllowlist.active.is_(True))
        ).all()
    )
    control = db.get(PilotControl, "default")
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
        live_testers=sum(1 for row in passengers if row.passenger.is_live_tester),
        allowlist_entries=len(allowlist),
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
                is_live_tester=row.passenger.is_live_tester,
                on_allowlist=row.passenger.phone_e164 in allowlist,
            )
            for row in passengers
        ],
    )


def seed_clean_subset(db: Session, *, reset: bool = False) -> SeedReport:
    """Create the single pilot trip. The caller owns the transaction."""
    if reset:
        _reset(db)

    existing = db.scalar(select(Trip.id).where(Trip.id == TRIP_ID))
    if existing is not None:
        return _report(db, created=False, message="Pilot trip already exists.")

    _create(db)
    return _report(db, created=True, message="Pilot trip created.")
