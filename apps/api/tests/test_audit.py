from __future__ import annotations

from sqlalchemy import select

from app.db import SessionLocal
from app.domain.enums import CallJobStatus, TripStatus
from app.domain.models import AuditEvent, CallControl, CallJob
from app.domain.seed import TRIP_ID, seed_clean_subset


def _reset(*, paused: bool = False) -> None:
    with SessionLocal() as db:
        seed_clean_subset(db, reset=True)
        control = db.get(CallControl, "default")
        assert control is not None
        control.calls_paused = paused
        control.paused_reason = "Calls paused by operator" if paused else None
        db.commit()


def _trip(client) -> dict:
    response = client.get("/api/conductor/trips/current")
    assert response.status_code == 200, response.text
    return response.json()


def _stop(trip: dict, name: str) -> dict:
    return next(row for row in trip["stops"] if row["name"] == name)


def _events(trip_id: str = TRIP_ID) -> list[AuditEvent]:
    with SessionLocal() as db:
        return list(
            db.scalars(
                select(AuditEvent)
                .where(AuditEvent.trip_id == trip_id)
                .order_by(AuditEvent.created_at)
            ).all()
        )


def test_arrival_and_undo_write_audit_rows(client):
    _reset()
    trip = _trip(client)
    wakad = _stop(trip, "Wakad")

    arrival = client.post(
        f"/api/conductor/trips/{TRIP_ID}/stops/{wakad['id']}/arrive"
    )
    assert arrival.status_code == 200, arrival.text
    assert arrival.json()["jobs_created"] == 1

    undo = client.post(
        f"/api/conductor/trips/{TRIP_ID}/stops/{wakad['id']}/undo-arrival"
    )
    assert undo.status_code == 200, undo.text
    result = undo.json()
    assert result["jobs_cancelled"] == 1
    assert _stop(result["trip"], "Wakad")["status"] == "pending"
    # Marking Wakad auto-departed Pune Station; undoing restores it to arrived.
    assert _stop(result["trip"], "Pune Station")["status"] == "arrived"

    with SessionLocal() as db:
        jobs = list(db.scalars(select(CallJob)).all())
    assert [job.status for job in jobs] == [CallJobStatus.CANCELLED]

    actions = [event.action for event in _events()]
    assert actions == ["stop.arrival", "stop.arrival_undone"]

    log = client.get(f"/api/trips/{TRIP_ID}/audit")
    assert log.status_code == 200, log.text
    rows = log.json()
    assert [row["action"] for row in rows] == [
        "stop.arrival_undone",
        "stop.arrival",
    ]
    assert rows[0]["actor"] == "Suresh Pawar"
    assert rows[0]["details"]["cancelled_jobs"] == 1


def test_undo_only_reaches_the_latest_marked_stop(client):
    _reset(paused=True)
    trip = _trip(client)
    wakad = _stop(trip, "Wakad")
    hinjewadi = _stop(trip, "Hinjewadi")

    for stop in (wakad, hinjewadi):
        response = client.post(
            f"/api/conductor/trips/{TRIP_ID}/stops/{stop['id']}/arrive"
        )
        assert response.status_code == 200, response.text

    blocked = client.post(
        f"/api/conductor/trips/{TRIP_ID}/stops/{wakad['id']}/undo-arrival"
    )
    assert blocked.status_code == 409
    assert "Undo Hinjewadi first" in blocked.json()["error"]["message"]

    undo = client.post(
        f"/api/conductor/trips/{TRIP_ID}/stops/{hinjewadi['id']}/undo-arrival"
    )
    assert undo.status_code == 200, undo.text
    assert _stop(undo.json()["trip"], "Hinjewadi")["status"] == "pending"
    assert _stop(undo.json()["trip"], "Wakad")["status"] == "arrived"


def test_ops_status_change_is_audited_and_cancels_pending_calls(client):
    _reset()
    trip = _trip(client)
    wakad = _stop(trip, "Wakad")
    assert (
        client.post(
            f"/api/conductor/trips/{TRIP_ID}/stops/{wakad['id']}/arrive"
        ).status_code
        == 200
    )

    response = client.patch(
        f"/api/trips/{TRIP_ID}/status",
        json={"status": "cancelled", "note": "Bus broke down at Wakad"},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["trip"]["status"] == TripStatus.CANCELLED.value
    assert result["jobs_cancelled"] == 1

    with SessionLocal() as db:
        job = db.scalar(select(CallJob))
    assert job is not None
    assert job.status is CallJobStatus.CANCELLED

    events = [event for event in _events() if event.action == "trip.status_changed"]
    assert len(events) == 1
    assert "Bus broke down at Wakad" in (events[0].details or "")


def test_trip_audit_filters_by_action_and_query(client):
    _reset()
    trip = _trip(client)
    wakad = _stop(trip, "Wakad")
    client.post(f"/api/conductor/trips/{TRIP_ID}/stops/{wakad['id']}/arrive")

    by_action = client.get(f"/api/trips/{TRIP_ID}/audit?action=stop.arrival")
    assert by_action.status_code == 200, by_action.text
    assert len(by_action.json()) == 1

    by_query = client.get(f"/api/trips/{TRIP_ID}/audit?q=wakad")
    assert by_query.status_code == 200, by_query.text
    assert len(by_query.json()) == 1

    empty = client.get(f"/api/trips/{TRIP_ID}/audit?q=nothing-matches")
    assert empty.status_code == 200
    assert empty.json() == []
