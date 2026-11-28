from __future__ import annotations

import app.domain.models
import app.models  # noqa: F401
import pytest
from app.config import settings
from app.db import Base
from app.domain.enums import IssueCategory, IssueSeverity, IssueStatus
from app.domain.models import (
    CallJob,
    Issue,
    ManifestPassenger,
    PilotAllowlist,
    Trip,
    TripStop,
)
from app.domain.phone import normalize_e164
from app.domain.seed import SEED_PASSENGER_IDS, TRIP_ID, seed_clean_subset
from app.migrations import current_revision, run_migrations
from app.models import Passenger
from app.timeutils import utcnow
from sqlalchemy import create_engine, func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker


@pytest.fixture()
def clean_session(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "live_tester_numbers", "+919000000001")
    monkeypatch.setattr(settings, "test_phone_number", "")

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
    assert first.live_testers == 2
    assert first.allowlist_entries == 1
    assert first.calls_paused is True
    assert len(first.passengers) == 10
    assert all(row.phone_masked.startswith("••••") for row in first.passengers)

    second = seed_clean_subset(db)
    db.commit()
    assert second.created is False
    assert second.trip_id == first.trip_id

    assert db.scalar(select(func.count(Trip.id))) == 1
    assert db.scalar(select(func.count(ManifestPassenger.id))) == 10
    assert db.scalar(select(func.count(CallJob.id))) == 0
    assert db.scalar(select(func.count(PilotAllowlist.id))) == 1


def test_manifest_matches_trip_stops_and_live_testers(clean_session):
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

    live = [row for row in rows if row.passenger.is_live_tester]
    synthetic = [row for row in rows if not row.passenger.is_live_tester]
    assert len(live) == 2
    assert len(synthetic) == len(rows) - 2
    assert all(row.passenger.consent_status == "synthetic" for row in synthetic)


def test_placeholders_are_never_allowlisted(clean_session, monkeypatch):
    db = clean_session
    monkeypatch.setattr(settings, "live_tester_numbers", "")
    monkeypatch.setattr(settings, "test_phone_number", "")

    report = _seed(db)
    assert report.live_testers == 2
    assert report.allowlist_entries == 0
    assert all(not row.on_allowlist for row in report.passengers)

    allowlist = db.scalars(select(PilotAllowlist)).all()
    assert allowlist == []

    monkeypatch.setattr(settings, "live_tester_numbers", "+919000000001")
    report = seed_clean_subset(db, reset=True)
    db.commit()
    allowlist = db.scalars(select(PilotAllowlist)).all()
    assert [row.phone_e164 for row in allowlist] == ["+919000000001"]
    assert report.allowlist_entries == 1
    assert sum(1 for row in report.passengers if row.on_allowlist) == 1
    assert not any(
        row.phone_masked.endswith("0002")
        for row in report.passengers
        if row.on_allowlist
    )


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
        "trips",
        "trip_stops",
        "manifest_passengers",
        "call_jobs",
        "alerts",
    } <= tables
    assert "alembic_version" in tables
    assert current_revision(engine) == "0004_webhook_payloads"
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
