from __future__ import annotations

import pytest
from sqlalchemy import select
from support import make_seed_riders_callable

from app.db import SessionLocal, get_db
from app.domain.enums import StopEventType
from app.domain.models import AuditEvent, CallJob, StopEvent, TripStop
from app.domain.seed import TRIP_ID, seed_clean_subset
from app.models import Passenger
from app.services import conductor as conductor_service


def _seed() -> TripStop:
    with SessionLocal() as db:
        seed_clean_subset(db, reset=True)
        make_seed_riders_callable(db)
        db.commit()
        stop = db.scalar(
            select(TripStop).where(
                TripStop.trip_id == TRIP_ID, TripStop.name == "Wakad"
            )
        )
        assert stop is not None
        db.expunge(stop)
        return stop


def test_request_session_rolls_back_on_exception(client):
    generator = get_db()
    db = next(generator)
    db.add(
        Passenger(
            id="psg_tx_probe",
            name="Transaction Probe",
            phone_e164="+910000009999",
            preferred_language="en",
        )
    )
    db.flush()

    with pytest.raises(RuntimeError):
        generator.throw(RuntimeError("request failed"))

    with SessionLocal() as check:
        assert check.get(Passenger, "psg_tx_probe") is None


def test_failed_arrival_rolls_back_every_write(client, monkeypatch):
    stop = _seed()

    def explode(*_args, **_kwargs):
        raise RuntimeError("queue failed")

    monkeypatch.setattr(conductor_service, "_queue_jobs", explode)

    with SessionLocal() as db:
        with pytest.raises(RuntimeError):
            conductor_service.mark_arrival(db, TRIP_ID, stop.id)
        db.rollback()

    with SessionLocal() as db:
        current = db.get(TripStop, stop.id)
        assert current is not None
        assert current.status.value == "pending"
        assert current.actual_arrival_at is None

        arrivals = db.scalars(
            select(StopEvent).where(
                StopEvent.trip_id == TRIP_ID,
                StopEvent.stop_id == stop.id,
                StopEvent.event_type == StopEventType.ARRIVAL,
            )
        ).all()
        assert arrivals == []

        audits = db.scalars(
            select(AuditEvent).where(
                AuditEvent.trip_id == TRIP_ID,
                AuditEvent.action == "stop.arrival",
            )
        ).all()
        assert audits == []

        jobs = db.scalars(
            select(CallJob).where(
                CallJob.trip_id == TRIP_ID, CallJob.stop_id == stop.id
            )
        ).all()
        assert jobs == []
