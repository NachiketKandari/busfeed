from __future__ import annotations

import sqlite3
from datetime import timedelta

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload
from support import make_seed_riders_callable

from app.db import SessionLocal
from app.domain.enums import CallJobStatus, CallStatus
from app.domain.errors import ConflictError
from app.domain.models import CallAttempt, CallControl, CallJob, WorkerHeartbeat
from app.domain.seed import seed_clean_subset
from app.services.call_controls import pause_calls
from app.services.call_jobs import (
    CallJobSnapshot,
    begin_attempt,
    claim_due_jobs,
    finish_attempt,
    process_due_jobs,
    recover_stale_jobs,
    reschedule_now,
    touch_heartbeat,
    worker_health,
)
from app.services.providers import CallResult, MockCallProvider
from app.timeutils import utcnow
from app.worker import run_iteration


def _reset_and_unpause() -> None:
    with SessionLocal() as db:
        seed_clean_subset(db, reset=True)
        make_seed_riders_callable(db)
        control = db.get(CallControl, "default")
        assert control is not None
        control.calls_paused = False
        control.paused_reason = None
        control.paused_at = None
        db.execute(delete(WorkerHeartbeat))
        db.commit()


@pytest.fixture()
def worker_client(client, monkeypatch):
    _reset_and_unpause()
    return client


def _trip(client) -> dict:
    response = client.get("/api/conductor/trips/current")
    assert response.status_code == 200, response.text
    return response.json()


def _stop(trip: dict, name: str) -> dict:
    return next(row for row in trip["stops"] if row["name"] == name)


def _arrive(client) -> str:
    trip = _trip(client)
    wakad = _stop(trip, "Wakad")
    response = client.post(
        f"/api/conductor/trips/{trip['id']}/stops/{wakad['id']}/arrive"
    )
    assert response.status_code == 200, response.text
    with SessionLocal() as db:
        job = db.scalar(select(CallJob))
        assert job is not None
        return job.id


def _mark_due(job_id: str, when=None) -> None:
    with SessionLocal() as db:
        job = db.get(CallJob, job_id)
        assert job is not None
        job.due_at = when or (utcnow() - timedelta(minutes=1))
        db.commit()


def _job_state(job_id: str) -> dict:
    with SessionLocal() as db:
        job = db.scalar(
            select(CallJob)
            .where(CallJob.id == job_id)
            .options(selectinload(CallJob.attempts))
        )
        assert job is not None
        return {
            "status": job.status,
            "attempt_count": job.attempt_count,
            "due_at": job.due_at,
            "last_error": job.last_error,
            "attempts": [
                {
                    "id": attempt.id,
                    "number": attempt.attempt_number,
                    "status": attempt.status,
                    "provider": attempt.provider,
                    "provider_call_id": attempt.provider_call_id,
                    "duration_seconds": attempt.duration_seconds,
                }
                for attempt in sorted(job.attempts, key=lambda row: row.attempt_number)
            ],
        }


def _process(provider, *, now=None):
    with SessionLocal() as db:
        return process_due_jobs(db, provider, now=now or utcnow())


def test_due_job_becomes_one_completed_attempt(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    now = utcnow()

    outcomes = _process(MockCallProvider("answered"), now=now)

    assert len(outcomes) == 1
    assert outcomes[0].job_status is CallJobStatus.COMPLETED
    assert outcomes[0].call_status is CallStatus.COMPLETED
    state = _job_state(job_id)
    assert state["status"] is CallJobStatus.COMPLETED
    assert state["attempt_count"] == 1
    assert len(state["attempts"]) == 1
    attempt = state["attempts"][0]
    assert attempt["number"] == 1
    assert attempt["status"] is CallStatus.COMPLETED
    assert attempt["provider"] == "mock"
    assert attempt["provider_call_id"].startswith("mock_")
    assert attempt["duration_seconds"] == 90

    assert _process(MockCallProvider("answered"), now=now + timedelta(hours=1)) == []
    assert len(_job_state(job_id)["attempts"]) == 1


def test_job_is_not_dialled_before_its_due_time(worker_client):
    job_id = _arrive(worker_client)

    outcomes = _process(MockCallProvider("answered"), now=utcnow())

    assert outcomes == []
    state = _job_state(job_id)
    assert state["status"] is CallJobStatus.SCHEDULED
    assert state["attempt_count"] == 0
    assert state["attempts"] == []


def test_no_answer_schedules_exactly_one_retry(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    first_now = utcnow()

    first = _process(MockCallProvider("no_answer"), now=first_now)
    assert len(first) == 1
    assert first[0].retry_scheduled is True
    state = _job_state(job_id)
    assert state["status"] is CallJobStatus.SCHEDULED
    assert state["attempt_count"] == 1
    assert "No answer" in state["last_error"]
    assert state["due_at"] == first_now + timedelta(minutes=10)

    second = _process(
        MockCallProvider("no_answer"),
        now=state["due_at"] + timedelta(seconds=1),
    )
    assert len(second) == 1
    assert second[0].retry_scheduled is False
    final = _job_state(job_id)
    assert final["status"] is CallJobStatus.NO_ANSWER
    assert final["attempt_count"] == 2
    assert [row["number"] for row in final["attempts"]] == [1, 2]
    assert all(row["status"] is CallStatus.NO_ANSWER for row in final["attempts"])

    assert (
        _process(
            MockCallProvider("no_answer"),
            now=first_now + timedelta(hours=1),
        )
        == []
    )
    assert len(_job_state(job_id)["attempts"]) == 2


def test_failure_retries_then_fails(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    first_now = utcnow()

    _process(MockCallProvider("failed"), now=first_now)
    state = _job_state(job_id)
    assert state["status"] is CallJobStatus.SCHEDULED
    assert state["attempt_count"] == 1

    _process(
        MockCallProvider("failed"),
        now=state["due_at"] + timedelta(seconds=1),
    )
    final = _job_state(job_id)
    assert final["status"] is CallJobStatus.FAILED
    assert final["attempt_count"] == 2
    assert all(row["status"] is CallStatus.FAILED for row in final["attempts"])


class _CutCallProvider:
    """Answered, then the line dropped and the provider reported a failure."""

    name = "mock"

    def place_call(self, request):
        return CallResult(
            status=CallStatus.FAILED,
            provider_call_id="mock_cut_1",
            duration_seconds=42,
            error="Call disconnected.",
        )


def test_failure_after_the_passenger_answered_is_not_retried(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    now = utcnow()

    outcomes = _process(_CutCallProvider(), now=now)

    assert len(outcomes) == 1
    assert outcomes[0].retry_scheduled is False
    assert outcomes[0].job_status is CallJobStatus.FAILED
    state = _job_state(job_id)
    assert state["status"] is CallJobStatus.FAILED
    assert state["attempt_count"] == 1
    assert "already answered" in state["last_error"]

    # No second dial, even long after the retry window would have opened.
    assert _process(MockCallProvider("answered"), now=now + timedelta(hours=1)) == []
    assert len(_job_state(job_id)["attempts"]) == 1


def test_failure_after_the_call_went_in_progress_is_not_retried(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    now = utcnow()
    with SessionLocal() as db:
        claimed = claim_due_jobs(db, now=now)
        assert claimed == [job_id]
        snapshot = begin_attempt(db, job_id, now=now, provider_name="bolna")
        assert snapshot is not None
        # A webhook already told us the passenger picked up.
        attempt = db.get(CallAttempt, snapshot.call_attempt_id)
        assert attempt is not None
        attempt.status = CallStatus.IN_PROGRESS
        db.commit()

        outcome = finish_attempt(
            db,
            snapshot,
            CallResult(
                status=CallStatus.FAILED,
                provider_call_id="bolna_cut_1",
                duration_seconds=0,
                error="Transport error.",
            ),
            now=now + timedelta(seconds=30),
        )

    assert outcome.retry_scheduled is False
    state = _job_state(job_id)
    assert state["status"] is CallJobStatus.FAILED
    assert state["attempt_count"] == 1
    assert "already answered" in state["last_error"]


def test_declined_call_is_terminal_with_a_reason(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    now = utcnow()
    with SessionLocal() as db:
        claimed = claim_due_jobs(db, now=now)
        assert claimed == [job_id]
        snapshot = begin_attempt(db, job_id, now=now, provider_name="bolna")
        assert snapshot is not None
        outcome = finish_attempt(
            db,
            snapshot,
            CallResult(
                status=CallStatus.DECLINED,
                provider_call_id="bolna_declined_1",
                duration_seconds=18,
                error="Passenger declined the call.",
            ),
            now=now + timedelta(seconds=20),
        )

    assert outcome.retry_scheduled is False
    state = _job_state(job_id)
    assert state["status"] is CallJobStatus.FAILED
    assert state["attempt_count"] == 1
    assert "declined" in state["last_error"].lower()


def test_terminal_attempt_cannot_regress(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    _process(MockCallProvider("answered"), now=utcnow())
    state = _job_state(job_id)

    snapshot = CallJobSnapshot(
        job_id=job_id,
        call_attempt_id=state["attempts"][0]["id"],
        attempt_number=1,
        trip_id="trp_demo_001",
        stop_id="stp_demo_001_02",
        stop_name="Wakad",
        trip_route="Pune → Mumbai",
        service_name="Deccan Voyager",
        bus_number="MH-12-PQ-4821",
        conductor_name="Suresh Pawar",
        manifest_passenger_id="mfp_demo_001_01",
        passenger_name="Riya Kulkarni",
        phone_e164="+919000000001",
        language="hi",
        is_test=True,
    )
    with SessionLocal() as db:
        outcome = finish_attempt(
            db,
            snapshot,
            CallResult(status=CallStatus.NO_ANSWER),
            now=utcnow(),
        )

    assert outcome.job_status is CallJobStatus.COMPLETED
    assert outcome.call_status is CallStatus.COMPLETED
    assert _job_state(job_id)["status"] is CallJobStatus.COMPLETED


def test_pause_cancels_queued_jobs_and_heartbeat_reports_paused(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    now = utcnow()
    with SessionLocal() as db:
        assert claim_due_jobs(db, now=now) == [job_id]

    with SessionLocal() as db:
        pause_calls(db, "Test pause")

    state = _job_state(job_id)
    assert state["status"] is CallJobStatus.CANCELLED
    assert state["attempts"] == []
    assert _process(MockCallProvider("answered"), now=now) == []

    with SessionLocal() as db:
        assert run_iteration(db, MockCallProvider("answered"), now=now) == []
        health = worker_health(db)
    assert health.status == "paused"
    assert health.ready is True


def test_restart_requeues_claimed_job_without_duplicate(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    now = utcnow()
    with SessionLocal() as db:
        assert claim_due_jobs(db, now=now) == [job_id]
        job = db.get(CallJob, job_id)
        assert job is not None
        job.updated_at = now - timedelta(minutes=10)
        db.commit()

    with SessionLocal() as db:
        recovered = recover_stale_jobs(db, now=now, stale_seconds=60)
    assert recovered == {"requeued": 1, "failed": 0}
    assert _job_state(job_id)["status"] is CallJobStatus.SCHEDULED

    outcomes = _process(MockCallProvider("answered"), now=now)
    assert len(outcomes) == 1
    assert len(_job_state(job_id)["attempts"]) == 1


def test_restart_fails_stale_dial_without_redial(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    now = utcnow()
    with SessionLocal() as db:
        assert claim_due_jobs(db, now=now) == [job_id]
        snapshot = begin_attempt(db, job_id, now=now)
        assert snapshot is not None
        job = db.get(CallJob, job_id)
        attempt = db.get(CallAttempt, snapshot.call_attempt_id)
        assert job is not None and attempt is not None
        assert job.status is CallJobStatus.DIALING
        assert attempt.status is CallStatus.RINGING
        job.updated_at = now - timedelta(minutes=10)
        attempt.updated_at = now - timedelta(minutes=10)
        db.commit()

    with SessionLocal() as db:
        recovered = recover_stale_jobs(db, now=now, stale_seconds=60)
    assert recovered == {"requeued": 0, "failed": 1}

    state = _job_state(job_id)
    assert state["status"] is CallJobStatus.FAILED
    assert state["attempt_count"] == 1
    assert len(state["attempts"]) == 1
    assert state["attempts"][0]["status"] is CallStatus.FAILED
    assert _process(MockCallProvider("answered"), now=now + timedelta(hours=1)) == []
    assert len(_job_state(job_id)["attempts"]) == 1


def test_cancel_endpoint_and_job_listing(worker_client):
    job_id = _arrive(worker_client)
    trip = _trip(worker_client)

    listing = worker_client.get(f"/api/call-jobs?trip_id={trip['id']}")
    assert listing.status_code == 200, listing.text
    assert len(listing.json()) == 1
    assert listing.json()[0]["status"] == "scheduled"
    assert listing.json()[0]["attempts"] == []

    cancelled = worker_client.post(
        f"/api/call-jobs/{job_id}/cancel",
        json={"reason": "Ops cancelled the test."},
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["last_error"] == "Ops cancelled the test."

    again = worker_client.post(f"/api/call-jobs/{job_id}/cancel", json={})
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "conflict"

    by_status = worker_client.get("/api/call-jobs?status=cancelled")
    assert by_status.status_code == 200
    assert [row["id"] for row in by_status.json()] == [job_id]
    assert worker_client.get("/api/call-jobs?status=completed").json() == []


def test_heartbeat_writes_are_throttled(worker_client):
    start = utcnow()
    with SessionLocal() as db:
        first = touch_heartbeat(db, status="running", now=start, min_interval=15)
    assert first.last_seen_at == start

    with SessionLocal() as db:
        skipped = touch_heartbeat(
            db,
            status="running",
            now=start + timedelta(seconds=5),
            min_interval=15,
        )
    assert skipped.last_seen_at == start

    changed = start + timedelta(seconds=6)
    with SessionLocal() as db:
        status_changed = touch_heartbeat(
            db, status="paused", now=changed, min_interval=15
        )
    assert status_changed.status == "paused"
    assert status_changed.last_seen_at == changed

    written = start + timedelta(seconds=16)
    with SessionLocal() as db:
        refreshed = touch_heartbeat(db, status="running", now=written, min_interval=15)
    assert refreshed.last_seen_at == written


def test_health_reports_worker_heartbeat(worker_client):
    missing = worker_client.get("/api/health")
    assert missing.status_code == 200
    assert missing.json()["worker"]["ready"] is False
    assert missing.json()["worker"]["status"] == "missing"

    with SessionLocal() as db:
        touch_heartbeat(db, status="idle", now=utcnow())

    healthy = worker_client.get("/api/health")
    assert healthy.status_code == 200
    assert healthy.json()["worker"]["ready"] is True
    assert healthy.json()["worker"]["status"] == "idle"

    integration = worker_client.get("/api/integrations/status")
    assert integration.status_code == 200
    assert integration.json()["worker"]["ready"] is True

    with SessionLocal() as db:
        heartbeat = db.get(WorkerHeartbeat, "worker")
        assert heartbeat is not None
        heartbeat.last_seen_at = utcnow() - timedelta(minutes=10)
        db.commit()

    stale = worker_client.get("/api/health")
    assert stale.status_code == 200
    assert stale.json()["worker"]["ready"] is False

def test_reschedule_now_overrides_the_arrival_timer(worker_client):
    job_id = _arrive(worker_client)
    before = _job_state(job_id)
    assert before["status"] is CallJobStatus.SCHEDULED
    assert before["due_at"] > utcnow() + timedelta(minutes=7)

    with SessionLocal() as db:
        out = reschedule_now(db, job_id)

    assert out.id == job_id
    assert out.status is CallJobStatus.SCHEDULED
    assert out.due_at <= utcnow() + timedelta(seconds=1)

    outcomes = _process(MockCallProvider("answered"), now=utcnow())
    assert len(outcomes) == 1
    assert _job_state(job_id)["attempt_count"] == 1


def test_reschedule_now_rejects_a_queued_job(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    with SessionLocal() as db:
        assert claim_due_jobs(db, now=utcnow()) == [job_id]

    with SessionLocal() as db, pytest.raises(ConflictError, match="already queued"):
        reschedule_now(db, job_id)


def test_reschedule_now_rejects_a_terminal_job(worker_client):
    job_id = _arrive(worker_client)
    _mark_due(job_id)
    _process(MockCallProvider("answered"), now=utcnow())

    with SessionLocal() as db, pytest.raises(ConflictError, match="already completed"):
        reschedule_now(db, job_id)


def test_reschedule_now_rejects_paused_calls(worker_client):
    job_id = _arrive(worker_client)
    with SessionLocal() as db:
        control = db.get(CallControl, "default")
        assert control is not None
        control.calls_paused = True
        db.commit()

    with SessionLocal() as db, pytest.raises(ConflictError, match="paused"):
        reschedule_now(db, job_id)


def test_reschedule_now_endpoint_moves_the_job(worker_client):
    job_id = _arrive(worker_client)

    response = worker_client.post(f"/api/call-jobs/{job_id}/reschedule-now")

    assert response.status_code == 200, response.text
    assert response.json()["id"] == job_id
    assert response.json()["status"] == "scheduled"
    assert _job_state(job_id)["due_at"] <= utcnow() + timedelta(seconds=1)


def test_iteration_polls_jobs_when_heartbeat_write_is_locked(worker_client, monkeypatch):
    """A busy heartbeat write must not skip the job poll for that cycle."""
    from app import worker as worker_module

    processed = 0

    def locked_heartbeat(*_args, **_kwargs):
        raise sqlite3.DatabaseError(
            'Hrana: `stream error: `Error { message: "SQLite error: '
            'database is locked", code: "SQLITE_BUSY" }``'
        )

    def fake_process_due_jobs(_db, _provider, *, now=None):
        nonlocal processed
        processed += 1
        return []

    monkeypatch.setattr(worker_module, "touch_heartbeat", locked_heartbeat)
    monkeypatch.setattr(worker_module, "process_due_jobs", fake_process_due_jobs)

    with SessionLocal() as db:
        outcomes = worker_module.run_iteration(db, MockCallProvider("answered"))

    assert outcomes == []
    assert processed == 1


def test_iteration_raises_non_lock_heartbeat_errors(worker_client, monkeypatch):
    from app import worker as worker_module

    def broken_heartbeat(*_args, **_kwargs):
        raise sqlite3.DatabaseError("no such table: worker_heartbeats")

    monkeypatch.setattr(worker_module, "touch_heartbeat", broken_heartbeat)

    with SessionLocal() as db, pytest.raises(sqlite3.DatabaseError):
        worker_module.run_iteration(db, MockCallProvider("answered"))


@pytest.mark.parametrize(
    "message",
    [
        "SQLite error: database is locked",
        "code: SQLITE_BUSY",
        "Hrana: stream error ... database is locked",
    ],
)
def test_transient_lock_detection(message):
    from app.worker import _is_transient_lock_error

    assert _is_transient_lock_error(sqlite3.DatabaseError(message)) is True


def test_transient_lock_detection_ignores_other_errors():
    from app.worker import _is_transient_lock_error

    assert _is_transient_lock_error(sqlite3.DatabaseError("no such table")) is False
