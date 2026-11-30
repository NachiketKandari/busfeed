from __future__ import annotations

import pytest
from sqlalchemy import select
from support import make_seed_riders_callable

from app.config import settings
from app.db import SessionLocal
from app.domain.enums import CallJobStatus, StopEventType
from app.domain.models import CallControl, CallJob, StopEvent
from app.domain.seed import TRIP_ID, seed_clean_subset
from app.timeutils import utcnow


def _reset_and_unpause() -> None:
    with SessionLocal() as db:
        seed_clean_subset(db, reset=True)
        make_seed_riders_callable(db)
        control = db.get(CallControl, "default")
        assert control is not None
        control.calls_paused = False
        control.paused_reason = None
        control.paused_at = None
        db.commit()


def _reset_and_pause(reason: str) -> None:
    with SessionLocal() as db:
        seed_clean_subset(db, reset=True)
        make_seed_riders_callable(db)
        control = db.get(CallControl, "default")
        assert control is not None
        control.calls_paused = True
        control.paused_reason = reason
        control.paused_at = utcnow()
        db.commit()


def _jobs() -> list[CallJob]:
    with SessionLocal() as db:
        return list(db.scalars(select(CallJob)).all())


def _exception_events() -> list[StopEvent]:
    with SessionLocal() as db:
        return list(
            db.scalars(
                select(StopEvent).where(StopEvent.event_type == StopEventType.EXCEPTION)
            ).all()
        )


def _trip(client) -> dict:
    response = client.get("/api/conductor/trips/current")
    assert response.status_code == 200, response.text
    return response.json()


def _stop(trip: dict, name: str) -> dict:
    return next(row for row in trip["stops"] if row["name"] == name)


@pytest.fixture()
def conductor_client(client, monkeypatch):
    _reset_and_unpause()
    return client


def test_trip_list_for_switcher(conductor_client):
    response = conductor_client.get("/api/conductor/trips")
    assert response.status_code == 200, response.text
    rows = response.json()
    current = _trip(conductor_client)
    assert rows
    row = next(item for item in rows if item["id"] == current["id"])
    assert row["route"] == current["route"]
    assert row["conductor"] == current["conductor"]
    assert row["status"] == "in_progress"
    assert row["scheduled_start_at"]


def test_current_trip_view(conductor_client):
    trip = _trip(conductor_client)
    assert trip["id"] == TRIP_ID
    assert len(trip["stops"]) == 9
    assert trip["next_stop_id"] == _stop(trip, "Wakad")["id"]
    assert trip["calls_paused"] is False
    assert trip["manifest"] == {
        "total": 10,
    }
    assert _stop(trip, "Pune Station")["status"] == "departed"
    assert _stop(trip, "Wakad")["status"] == "pending"
    assert trip["alerts"] == []
    assert trip["exceptions"] == []


def test_arrival_queues_riders_for_the_stop(conductor_client):
    trip = _trip(conductor_client)
    wakad = _stop(trip, "Wakad")

    response = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/stops/{wakad['id']}/arrive"
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["already_arrived"] is False
    assert result["jobs_created"] == 1
    assert result["jobs_queued"] == 1
    assert result["calls_paused"] is False

    arrived = next(row for row in result["trip"]["stops"] if row["id"] == wakad["id"])
    assert arrived["status"] == "arrived"
    assert result["trip"]["next_stop_id"] == _stop(result["trip"], "Hinjewadi")["id"]

    jobs = _jobs()
    assert len(jobs) == 1
    assert jobs[0].status is CallJobStatus.SCHEDULED
    assert jobs[0].attempt_count == 0
    assert jobs[0].max_attempts == 2
    delta = (jobs[0].due_at - utcnow()).total_seconds()
    assert 7 * 60 <= delta <= 8 * 60 + 5

    duplicate = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/stops/{wakad['id']}/arrive"
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["already_arrived"] is True
    assert duplicate.json()["jobs_created"] == 0
    assert duplicate.json()["jobs_queued"] == 1
    assert len(_jobs()) == 1


def test_arrival_uses_the_configured_call_delay(conductor_client, monkeypatch):
    monkeypatch.setattr(settings, "call_delay_minutes", 2)
    trip = _trip(conductor_client)
    wakad = _stop(trip, "Wakad")

    response = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/stops/{wakad['id']}/arrive"
    )

    assert response.status_code == 200, response.text
    jobs = _jobs()
    assert len(jobs) == 1
    delta = (jobs[0].due_at - utcnow()).total_seconds()
    assert 110 <= delta <= 125


def test_arrival_queues_every_rider_for_the_stop(conductor_client):
    trip = _trip(conductor_client)
    dadar = _stop(trip, "Dadar")

    response = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/stops/{dadar['id']}/arrive"
    )
    assert response.status_code == 200, response.text
    assert response.json()["jobs_created"] == 2
    assert response.json()["jobs_queued"] == 2
    assert len(_jobs()) == 2


def test_kill_switch_blocks_and_cancels_jobs(conductor_client):
    trip = _trip(conductor_client)
    wakad = _stop(trip, "Wakad")
    conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/stops/{wakad['id']}/arrive"
    )
    assert len(_jobs()) == 1

    paused = conductor_client.post(
        "/api/call-controls/pause", json={"reason": "Conductor break"}
    )
    assert paused.status_code == 200
    assert paused.json()["calls_paused"] is True
    assert paused.json()["reason"] == "Conductor break"
    assert _jobs()[0].status is CallJobStatus.CANCELLED

    _reset_and_pause("Still paused")
    trip = _trip(conductor_client)
    wakad = _stop(trip, "Wakad")
    response = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/stops/{wakad['id']}/arrive"
    )
    assert response.status_code == 200
    assert response.json()["calls_paused"] is True
    assert response.json()["jobs_created"] == 0
    assert _jobs() == []

    resumed = conductor_client.post("/api/call-controls/resume")
    assert resumed.status_code == 200
    assert resumed.json()["calls_paused"] is False


def test_exception_is_recorded_and_visible(conductor_client):
    trip = _trip(conductor_client)
    wakad = _stop(trip, "Wakad")

    response = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/stops/{wakad['id']}/exceptions",
        json={
            "exception_type": "passenger_did_not_get_off",
            "note": "Passenger stayed on board.",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["exception"]["exception_type"] == "passenger_did_not_get_off"
    assert body["exception"]["stop_name"] == "Wakad"
    assert body["alert"] is None

    refreshed = _trip(conductor_client)
    assert len(refreshed["exceptions"]) == 1
    assert (
        _stop(refreshed, "Wakad")["exceptions"][0]["note"]
        == "Passenger stayed on board."
    )
    events = _exception_events()
    assert len(events) == 1
    assert events[0].exception_type.value == "passenger_did_not_get_off"


def test_safety_exception_creates_urgent_alert(conductor_client):
    trip = _trip(conductor_client)
    talegaon = _stop(trip, "Talegaon")

    response = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/stops/{talegaon['id']}/exceptions",
        json={"exception_type": "safety_medical", "note": "Passenger felt dizzy."},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["alert"] is not None
    assert body["alert"]["type"] == "safety"
    assert body["alert"]["severity"] == "urgent"
    assert body["alert"]["source"] == "conductor"
    assert body["alert"]["status"] == "open"
    assert body["alert"]["stop_name"] == "Talegaon"

    refreshed = _trip(conductor_client)
    assert len(refreshed["alerts"]) == 1
    assert refreshed["alerts"][0]["message"] == "Passenger felt dizzy."
    assert refreshed["alerts"][0]["severity"] == "urgent"


def test_conductor_alert_can_be_acknowledged(conductor_client):
    trip = _trip(conductor_client)
    hinjewadi = _stop(trip, "Hinjewadi")

    created = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/alerts",
        json={
            "type": "operational",
            "severity": "warning",
            "message": "AC is not cooling.",
            "stop_id": hinjewadi["id"],
        },
    )
    assert created.status_code == 200, created.text
    alert = created.json()
    assert alert["severity"] == "warning"
    assert alert["stop_name"] == "Hinjewadi"

    ack = conductor_client.post(
        f"/api/conductor/alerts/{alert['id']}/acknowledge",
        json={"acknowledged_by": "Suresh"},
    )
    assert ack.status_code == 200, ack.text
    acked = ack.json()
    assert acked["status"] == "acknowledged"
    assert acked["acknowledged_by"] == "Suresh"
    assert acked["acknowledged_at"] is not None

    again = conductor_client.post(
        f"/api/conductor/alerts/{alert['id']}/acknowledge", json={}
    )
    assert again.status_code == 200
    assert again.json()["acknowledged_by"] == "Suresh"


def test_safety_alert_is_forced_urgent(conductor_client):
    trip = _trip(conductor_client)
    response = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/alerts",
        json={
            "type": "safety",
            "severity": "warning",
            "message": "Hard braking near Talegaon.",
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["severity"] == "urgent"


def test_alert_validation_and_missing_stop(conductor_client):
    trip = _trip(conductor_client)

    short = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/alerts",
        json={"type": "other", "message": "x"},
    )
    assert short.status_code == 422

    missing = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/alerts",
        json={"type": "other", "message": "Test alert", "stop_id": "stp_missing"},
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_call_controls_report_paused_state(conductor_client):
    response = conductor_client.get("/api/call-controls")
    assert response.status_code == 200
    body = response.json()
    assert body["calls_paused"] is False
    assert set(body) == {"calls_paused", "reason", "updated_at"}


def test_arrival_rejects_unknown_stop(conductor_client):
    trip = _trip(conductor_client)
    response = conductor_client.post(
        f"/api/conductor/trips/{trip['id']}/stops/stp_missing/arrive"
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
