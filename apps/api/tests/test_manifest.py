from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select

from app.config import settings
from app.db import SessionLocal
from app.domain.enums import CallJobStatus
from app.domain.models import CallControl, CallJob, Passenger
from app.domain.seed import TRIP_ID, seed_clean_subset
from app.services.call_jobs import process_due_jobs
from app.services.providers import MockCallProvider
from app.timeutils import utcnow

RIDER_PHONE = "+919000000099"


def _reset() -> None:
    with SessionLocal() as db:
        seed_clean_subset(db, reset=True)
        control = db.get(CallControl, "default")
        assert control is not None
        control.calls_paused = False
        control.paused_reason = None
        control.paused_at = None
        db.commit()


@pytest.fixture()
def manifest_client(client, monkeypatch):
    monkeypatch.setattr(settings, "worker_provider", "mock")
    _reset()
    return client


def _trip(client) -> dict:
    response = client.get(f"/api/trips/{TRIP_ID}")
    assert response.status_code == 200, response.text
    return response.json()


def _stop_id(client, name: str = "Wakad") -> str:
    return next(row["id"] for row in _trip(client)["stops"] if row["name"] == name)


def _add_rider(
    client,
    *,
    phone: str = RIDER_PHONE,
    seat: str | None = None,
    consent_confirmed: bool = True,
):
    payload = {
        "name": "Test Rider",
        "phone": phone,
        "destination_stop_id": _stop_id(client),
        "language": "hi",
        "consent_confirmed": consent_confirmed,
    }
    if seat is not None:
        payload["seat"] = seat
    return client.post(f"/api/trips/{TRIP_ID}/manifest", json=payload)


def test_add_rider_and_call_now_dials_through_the_worker(manifest_client):
    response = _add_rider(manifest_client)
    assert response.status_code == 201, response.text
    body = response.json()
    row = body["row"]
    assert row["seat"] == "6A"
    assert row["can_call"] is True
    assert row["call_block_reason"] is None
    assert row["call_job_id"] is None
    assert "added" in body["message"].lower()

    detail = _trip(manifest_client)
    assert any(item["manifest_passenger_id"] == row["manifest_passenger_id"] for item in detail["manifest"])

    call = manifest_client.post(
        f"/api/trips/{TRIP_ID}/manifest/{row['manifest_passenger_id']}/call-now"
    )
    assert call.status_code == 200, call.text
    job = call.json()["job"]
    assert job["status"] == "scheduled"
    assert job["stop_name"] == "Wakad"
    assert job["passenger_name"] == "Test Rider"

    with SessionLocal() as db:
        stored = db.get(CallJob, job["id"])
        assert stored is not None
        assert stored.due_at <= utcnow() + timedelta(seconds=2)
        passenger = db.scalar(select(Passenger).where(Passenger.phone_e164 == RIDER_PHONE))
        assert passenger is not None
        outcomes = process_due_jobs(db, MockCallProvider("answered"), now=utcnow())

    assert len(outcomes) == 1
    assert outcomes[0].job_status is CallJobStatus.COMPLETED

    refreshed = _trip(manifest_client)
    updated = next(
        item for item in refreshed["manifest"] if item["manifest_passenger_id"] == row["manifest_passenger_id"]
    )
    assert updated["call_status"] == "completed"
    assert updated["can_call"] is False
    assert updated["call_block_reason"] == "This call is completed."


def test_rider_without_consent_is_not_callable(manifest_client):
    response = _add_rider(manifest_client)
    assert response.status_code == 201, response.text
    row = response.json()["row"]

    with SessionLocal() as db:
        passenger = db.scalar(
            select(Passenger).where(Passenger.phone_e164 == RIDER_PHONE)
        )
        assert passenger is not None
        passenger.consent_status = "pending"
        db.commit()

    detail = _trip(manifest_client)
    blocked = next(
        item
        for item in detail["manifest"]
        if item["manifest_passenger_id"] == row["manifest_passenger_id"]
    )
    assert blocked["can_call"] is False
    assert "consent" in blocked["call_block_reason"].lower()

    call = manifest_client.post(
        f"/api/trips/{TRIP_ID}/manifest/{row['manifest_passenger_id']}/call-now"
    )
    assert call.status_code == 409
    assert "consent" in call.json()["error"]["message"].lower()


def test_adding_a_rider_requires_consent_and_a_valid_phone(manifest_client):
    no_consent = _add_rider(manifest_client, consent_confirmed=False)
    assert no_consent.status_code == 400
    assert "consented" in no_consent.json()["error"]["message"]

    bad_phone = _add_rider(manifest_client, phone="not-a-number")
    assert bad_phone.status_code == 400
    assert "E.164" in bad_phone.json()["error"]["message"]


def test_duplicate_seat_and_duplicate_rider_are_rejected(manifest_client):
    first = _add_rider(manifest_client)
    assert first.status_code == 201, first.text

    duplicate_seat = _add_rider(manifest_client, phone="+919000000098", seat="1A")
    assert duplicate_seat.status_code == 409
    assert "already taken" in duplicate_seat.json()["error"]["message"]

    duplicate_rider = _add_rider(manifest_client)
    assert duplicate_rider.status_code == 409
    assert "already on the trip manifest" in duplicate_rider.json()["error"]["message"]


def test_call_now_is_blocked_while_calls_are_paused(manifest_client):
    response = _add_rider(manifest_client)
    row = response.json()["row"]

    with SessionLocal() as db:
        control = db.get(CallControl, "default")
        assert control is not None
        control.calls_paused = True
        db.commit()

    call = manifest_client.post(
        f"/api/trips/{TRIP_ID}/manifest/{row['manifest_passenger_id']}/call-now"
    )
    assert call.status_code == 409
    assert "paused" in call.json()["error"]["message"].lower()

    detail = _trip(manifest_client)
    paused_row = next(
        item for item in detail["manifest"] if item["manifest_passenger_id"] == row["manifest_passenger_id"]
    )
    assert paused_row["can_call"] is False
    assert "paused" in paused_row["call_block_reason"].lower()


def test_live_provider_without_bolna_config_is_not_callable(manifest_client, monkeypatch):
    monkeypatch.setattr(settings, "worker_provider", "bolna")
    monkeypatch.setattr(settings, "bolna_api_key", "")
    monkeypatch.setattr(settings, "bolna_agent_id", "")

    response = _add_rider(manifest_client)
    assert response.status_code == 201, response.text
    row = response.json()["row"]
    assert row["can_call"] is False
    assert "not configured" in row["call_block_reason"]
