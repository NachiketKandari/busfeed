from __future__ import annotations

import pytest
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

import app.domain.models
import app.models  # noqa: F401
from app.db import Base
from app.domain.enums import IssueCategory, IssueSeverity, IssueStatus
from app.domain.models import (
    CallJob,
    Issue,
    ManifestPassenger,
    Route,
    RouteStop,
    Trip,
    TripStop,
)
from app.domain.phone import is_callable_mobile, normalize_e164
from app.domain.seed import (
    ROUTE_ID,
    SEED_PASSENGER_IDS,
    TRIP_ID,
    seed_clean_subset,
)
from app.migrations import current_revision, run_migrations
from app.models import Passenger
from app.timeutils import utcnow


@pytest.fixture()
def clean_session(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'clean.db').as_posix()}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(
        bind=engine, autoflush=False, expire_on_commit=False, class_=Session
    )
    with factory() as session:
        yield session
    engine.dispose()


def _seed(db: Session):
    report = seed_clean_subset(db, reset=True)
    db.commit()
    return report


def test_seed_is_idempotent_and_masks_phones(clean_session):
    db = clean_session
    first = _seed(db)
    assert first.created is True
    assert first.calls_paused is False
    assert len(first.passengers) == 10
    assert all(row.phone_masked.startswith("••••") for row in first.passengers)

    second = seed_clean_subset(db)
    db.commit()
    assert second.created is False
    assert second.trip_id == first.trip_id

    assert db.scalar(select(func.count(Trip.id))) == 1
    assert db.scalar(select(func.count(ManifestPassenger.id))) == 10
    assert db.scalar(select(func.count(CallJob.id))) == 0
    assert db.scalar(select(func.count(Route.id))) == 1
    assert db.scalar(select(func.count(RouteStop.id))) == 9
    trip = db.get(Trip, TRIP_ID)
    assert trip is not None and trip.route_id == ROUTE_ID


def test_manifest_matches_trip_stops(clean_session):
    db = clean_session
    _seed(db)

    trip = db.get(Trip, TRIP_ID)
    rows = db.scalars(
        select(ManifestPassenger).where(ManifestPassenger.trip_id == trip.id)
    ).all()
    assert 8 <= len(rows) <= 12
    assert len({row.seat for row in rows}) == len(rows)

    stop_ids = {
        stop.id
        for stop in db.scalars(
            select(TripStop).where(TripStop.trip_id == trip.id)
        ).all()
    }
    for row in rows:
        assert row.destination_stop_id in stop_ids
        assert row.passenger.consent_status is None


def test_new_feedback_table_has_no_seven_rating_columns(clean_session):
    db = clean_session
    columns = {
        column["name"] for column in inspect(db.get_bind()).get_columns("call_feedback")
    }
    assert "overall_rating" in columns
    assert "feedback_note" in columns
    forbidden = {
        "cleanliness_rating",
        "safety_rating",
        "punctuality_rating",
        "bus_condition_rating",
        "stops_rating",
        "staff_rating",
        "would_recommend",
    }
    assert columns.isdisjoint(forbidden)


def test_resolved_issue_requires_owner_note_and_timestamp(clean_session):
    db = clean_session
    _seed(db)

    trip = db.get(Trip, TRIP_ID)
    stop = db.scalar(
        select(TripStop).where(TripStop.trip_id == trip.id).order_by(TripStop.sequence)
    )
    manifest = db.scalar(
        select(ManifestPassenger)
        .where(ManifestPassenger.trip_id == trip.id)
        .order_by(ManifestPassenger.seat)
    )

    db.add(
        Issue(
            id="iss_constraint_test",
            trip_id=trip.id,
            stop_id=stop.id,
            manifest_passenger_id=manifest.id,
            category=IssueCategory.SAFETY,
            severity=IssueSeverity.HIGH,
            description="Unsafe braking",
            status=IssueStatus.RESOLVED,
            resolved_at=utcnow(),
        )
    )
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()

    db.add(
        Issue(
            id="iss_constraint_test",
            trip_id=trip.id,
            stop_id=stop.id,
            manifest_passenger_id=manifest.id,
            category=IssueCategory.SAFETY,
            severity=IssueSeverity.HIGH,
            description="Unsafe braking",
            status=IssueStatus.RESOLVED,
            owner_name="Ops Lead",
            resolution_note="Driver coached and brake check scheduled.",
            resolved_at=utcnow(),
        )
    )
    db.commit()
    saved = db.get(Issue, "iss_constraint_test")
    assert saved.status is IssueStatus.RESOLVED
    assert saved.owner_name == "Ops Lead"


def test_migration_upgrade_from_empty_database(tmp_path):
    engine = create_engine(f"sqlite:///{(tmp_path / 'migrated.db').as_posix()}")
    run_migrations(engine)

    tables = set(inspect(engine).get_table_names())
    assert {
        "routes",
        "route_stops",
        "trips",
        "trip_stops",
        "manifest_passengers",
        "call_jobs",
        "alerts",
    } <= tables
    assert "pilot_allowlist" not in tables
    assert "alembic_version" in tables
    assert current_revision(engine) == "0009_recording_url"
    engine.dispose()


def test_seed_passenger_ids_are_stable(clean_session):
    db = clean_session
    _seed(db)
    ids = set(
        db.scalars(
            select(Passenger.id).where(Passenger.id.in_(SEED_PASSENGER_IDS))
        ).all()
    )
    assert ids == set(SEED_PASSENGER_IDS)


def test_phone_normalization():
    assert normalize_e164("+91 90000 00001") == "+919000000001"
    assert normalize_e164("0091-90000-00001") == "+919000000001"
    assert normalize_e164("12345") is None
    assert normalize_e164(None) is None


def test_indian_numbers_work_with_or_without_country_code():
    assert normalize_e164("9876543210") == "+919876543210"
    assert normalize_e164("09876543210") == "+919876543210"
    assert normalize_e164("919876543210") == "+919876543210"
    assert normalize_e164("+91 98765 43210") == "+919876543210"
    assert normalize_e164("8169562221") == "+918169562221"


def test_only_valid_mobiles_are_callable():
    assert is_callable_mobile("+918169562221")
    assert is_callable_mobile("+919876543210")
    assert not is_callable_mobile("+910000000001")
    assert not is_callable_mobile("+911234567890")
    assert not is_callable_mobile("+91987654321")
    assert not is_callable_mobile(None)
