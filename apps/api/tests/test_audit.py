from __future__ import annotations

from sqlalchemy import select
from support import make_seed_riders_callable

from app.db import SessionLocal
from app.domain.enums import CallJobStatus, CallStatus, TripStatus
from app.domain.models import AuditEvent, CallAttempt, CallControl, CallJob
from app.domain.seed import TRIP_ID, seed_clean_subset


def _reset(*, paused: bool = False) -> None:
    with SessionLocal() as db:
        seed_clean_subset(db, reset=True)
        make_seed_riders_callable(db)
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


def test_undo_allows_a_call_that_never_connected_and_requeues_it(client):
    _reset()
    trip = _trip(client)
    wakad = _stop(trip, "Wakad")
    assert (
        client.post(
            f"/api/conductor/trips/{TRIP_ID}/stops/{wakad['id']}/arrive"
        ).status_code
        == 200
    )

    with SessionLocal() as db:
        job = db.scalar(select(CallJob))
        assert job is not None
        first_due_at = job.due_at
        job.status = CallJobStatus.NO_ANSWER
        job.attempt_count = 2
        job.last_error = "No answer after the final attempt."
        db.add(
            CallAttempt(
                id="att_no_answer",
                job_id=job.id,
                attempt_number=1,
                provider="mock",
                status=CallStatus.NO_ANSWER,
                duration_seconds=0,
            )
        )
        db.commit()

    undo = client.post(
        f"/api/conductor/trips/{TRIP_ID}/stops/{wakad['id']}/undo-arrival"
    )
    assert undo.status_code == 200, undo.text
    assert _stop(undo.json()["trip"], "Wakad")["status"] == "pending"

    # Re-marking the stop reuses the same job row, with a fresh due time and a
    # new retry budget, instead of leaving the rider uncalled.
    again = client.post(
        f"/api/conductor/trips/{TRIP_ID}/stops/{wakad['id']}/arrive"
    )
    assert again.status_code == 200, again.text
    assert again.json()["jobs_created"] == 1

    with SessionLocal() as db:
        jobs = list(db.scalars(select(CallJob)).all())
    assert len(jobs) == 1
    assert jobs[0].status is CallJobStatus.SCHEDULED
    assert jobs[0].due_at > first_due_at
    assert jobs[0].attempt_count == 2
    assert jobs[0].max_attempts == 4
    assert jobs[0].last_error is None


def test_undo_keeps_a_connected_call_and_requeues_the_rest(client):
    _reset()
    trip = _trip(client)
    dadar = _stop(trip, "Dadar")
    assert (
        client.post(
            f"/api/conductor/trips/{TRIP_ID}/stops/{dadar['id']}/arrive"
        ).status_code
        == 200
    )

    with SessionLocal() as db:
        jobs = list(db.scalars(select(CallJob).order_by(CallJob.id)).all())
        assert len(jobs) == 2
        jobs[0].status = CallJobStatus.COMPLETED
        db.add(
            CallAttempt(
                id="att_completed",
                job_id=jobs[0].id,
                attempt_number=1,
                provider="mock",
                status=CallStatus.COMPLETED,
                duration_seconds=42,
            )
        )
        connected_job_id = jobs[0].id
        db.commit()

    undo = client.post(
        f"/api/conductor/trips/{TRIP_ID}/stops/{dadar['id']}/undo-arrival"
    )
    assert undo.status_code == 200, undo.text
    result = undo.json()
    assert result["jobs_kept"] == 1
    assert result["jobs_cancelled"] == 1
    assert _stop(result["trip"], "Dadar")["status"] == "pending"

    again = client.post(
        f"/api/conductor/trips/{TRIP_ID}/stops/{dadar['id']}/arrive"
    )
    assert again.status_code == 200, again.text
    assert again.json()["jobs_created"] == 1

    with SessionLocal() as db:
        jobs = list(db.scalars(select(CallJob).order_by(CallJob.id)).all())
    by_id = {job.id: job for job in jobs}
    assert len(jobs) == 2
    assert by_id[connected_job_id].status is CallJobStatus.COMPLETED
    assert sorted(job.status.value for job in jobs) == ["completed", "scheduled"]


def test_rearrival_does_not_repeat_a_connected_call(client):
    _reset()
    trip = _trip(client)
    wakad = _stop(trip, "Wakad")
    assert (
        client.post(
            f"/api/conductor/trips/{TRIP_ID}/stops/{wakad['id']}/arrive"
        ).status_code
        == 200
    )

    with SessionLocal() as db:
        job = db.scalar(select(CallJob))
        assert job is not None
        job.status = CallJobStatus.COMPLETED
        db.add(
            CallAttempt(
                id="att_completed_single",
                job_id=job.id,
                attempt_number=1,
                provider="mock",
                status=CallStatus.COMPLETED,
                duration_seconds=30,
            )
        )
        db.commit()

    undo = client.post(
        f"/api/conductor/trips/{TRIP_ID}/stops/{wakad['id']}/undo-arrival"
    )
    assert undo.status_code == 200, undo.text
    assert undo.json()["jobs_kept"] == 1

    again = client.post(
        f"/api/conductor/trips/{TRIP_ID}/stops/{wakad['id']}/arrive"
    )
    assert again.status_code == 200, again.text
    assert again.json()["jobs_created"] == 0
    assert "already connected" in again.json()["message"].lower()
    with SessionLocal() as db:
        job = db.scalar(select(CallJob))
    assert job is not None
    assert job.status is CallJobStatus.COMPLETED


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
