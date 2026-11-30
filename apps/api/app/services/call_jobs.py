from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..domain.enums import CallJobStatus, CallStatus, Language
from ..domain.errors import ConflictError, NotFoundError
from ..domain.models import (
    CallAttempt,
    CallJob,
    ManifestPassenger,
    WorkerHeartbeat,
)
from ..domain.phone import is_callable_mobile
from ..domain.policy import RETRY_DELAY_MINUTES
from ..domain.schemas import (
    CallAttemptOut,
    CallJobOut,
    WorkerHealthOut,
)
from ..models import Passenger
from ..timeutils import mask_phone, utcnow
from .call_controls import calls_paused
from .providers import CallProvider, CallRequest, CallResult

TERMINAL_JOB_STATUSES = frozenset(
    {
        CallJobStatus.COMPLETED,
        CallJobStatus.NO_ANSWER,
        CallJobStatus.FAILED,
        CallJobStatus.CANCELLED,
    }
)
TERMINAL_CALL_STATUSES = frozenset(
    {
        CallStatus.COMPLETED,
        CallStatus.NO_ANSWER,
        CallStatus.FAILED,
        CallStatus.DECLINED,
    }
)
RETRYABLE_CALL_STATUSES = frozenset({CallStatus.NO_ANSWER, CallStatus.FAILED})
PENDING_CALL_STATUSES = frozenset(
    {CallStatus.QUEUED, CallStatus.RINGING, CallStatus.IN_PROGRESS}
)
READY_WORKER_STATUSES = frozenset({"idle", "running", "polling", "paused"})


@dataclass(frozen=True)
class CallJobSnapshot:
    job_id: str
    call_attempt_id: str
    attempt_number: int
    trip_id: str
    stop_id: str
    stop_name: str
    trip_route: str
    service_name: str
    bus_number: str
    conductor_name: str
    manifest_passenger_id: str
    passenger_name: str
    phone_e164: str
    language: Language
    is_test: bool


@dataclass(frozen=True)
class JobOutcome:
    job_id: str
    call_attempt_id: str
    attempt_number: int
    job_status: CallJobStatus
    call_status: CallStatus
    retry_scheduled: bool
    next_due_at: datetime | None


def _load_job(db: Session, job_id: str) -> CallJob:
    job = db.scalar(
        select(CallJob)
        .where(CallJob.id == job_id)
        .options(
            selectinload(CallJob.stop),
            selectinload(CallJob.trip),
            selectinload(CallJob.manifest_passenger).selectinload(
                ManifestPassenger.passenger
            ),
            selectinload(CallJob.attempts),
        )
    )
    if job is None:
        raise NotFoundError("Call job not found.")
    return job


def _attempt_out(attempt: CallAttempt) -> CallAttemptOut:
    return CallAttemptOut(
        id=attempt.id,
        attempt_number=attempt.attempt_number,
        provider=attempt.provider,
        status=attempt.status,
        recipient_phone_masked=mask_phone(attempt.recipient_phone),
        is_test=attempt.is_test,
        started_at=attempt.started_at,
        ended_at=attempt.ended_at,
        duration_seconds=attempt.duration_seconds,
        summary=attempt.summary,
        error_message=attempt.error_message,
    )


def call_job_out(job: CallJob) -> CallJobOut:
    manifest = job.manifest_passenger
    passenger = manifest.passenger
    return CallJobOut(
        id=job.id,
        trip_id=job.trip_id,
        stop_id=job.stop_id,
        stop_name=job.stop.name,
        passenger_name=passenger.name,
        phone_masked=mask_phone(passenger.phone_e164),
        status=job.status,
        due_at=job.due_at,
        attempt_count=job.attempt_count,
        max_attempts=job.max_attempts,
        last_error=job.last_error,
        attempts=[
            _attempt_out(attempt)
            for attempt in sorted(job.attempts, key=lambda row: row.attempt_number)
        ],
    )


def list_call_jobs(
    db: Session,
    *,
    trip_id: str | None = None,
    status: CallJobStatus | None = None,
    limit: int = 100,
) -> list[CallJobOut]:
    query = (
        select(CallJob)
        .options(
            selectinload(CallJob.stop),
            selectinload(CallJob.trip),
            selectinload(CallJob.manifest_passenger).selectinload(
                ManifestPassenger.passenger
            ),
            selectinload(CallJob.attempts),
        )
        .order_by(CallJob.created_at.desc())
        .limit(limit)
    )
    if trip_id is not None:
        query = query.where(CallJob.trip_id == trip_id)
    if status is not None:
        query = query.where(CallJob.status == status)
    return [call_job_out(job) for job in db.scalars(query).all()]


def claim_due_jobs(
    db: Session, *, now: datetime | None = None, limit: int | None = None
) -> list[str]:
    """Atomically move due jobs from scheduled to queued.

    The conditional update is the claim. A second worker that sees the same
    row gets no returning value and skips it.
    """
    claim_time = now or utcnow()
    batch_size = limit if limit is not None else settings.worker_batch_size
    ids = list(
        db.scalars(
            select(CallJob.id)
            .where(
                CallJob.status == CallJobStatus.SCHEDULED,
                CallJob.due_at <= claim_time,
            )
            .order_by(CallJob.due_at)
            .limit(batch_size)
        ).all()
    )
    claimed: list[str] = []
    for job_id in ids:
        returned = db.execute(
            update(CallJob)
            .where(
                CallJob.id == job_id,
                CallJob.status == CallJobStatus.SCHEDULED,
            )
            .values(status=CallJobStatus.QUEUED, updated_at=claim_time)
            .returning(CallJob.id)
        ).scalar_one_or_none()
        if returned is not None:
            claimed.append(returned)
    if claimed:
        db.commit()
    else:
        db.rollback()
    return claimed


def dial_block_reason(passenger: Passenger) -> str | None:
    """Re-check the call gate immediately before dialling.

    Consent is assumed from the booking; an explicit opt-out is the only
    passenger-level gate.
    """
    if passenger.opted_out_at is not None or passenger.consent_status == "opted_out":
        return "Blocked: this rider opted out of calls."
    if not is_callable_mobile(passenger.phone_e164):
        return "Blocked: this is not a valid Indian mobile number."
    return None


def begin_attempt(
    db: Session,
    job_id: str,
    *,
    now: datetime | None = None,
    provider_name: str = "mock",
) -> CallJobSnapshot | None:
    """Create exactly one attempt for a claimed job.

    The conditional update prevents two workers from creating an attempt for
    the same job, and prevents a paused pilot from starting a new dial.
    """
    attempt_time = now or utcnow()
    job = _load_job(db, job_id)
    if job.status != CallJobStatus.QUEUED:
        db.rollback()
        return None

    if calls_paused(db):
        job.status = CallJobStatus.CANCELLED
        job.last_error = "Kill switch: calls paused"
        db.commit()
        return None

    manifest = job.manifest_passenger
    passenger = manifest.passenger
    blocked = dial_block_reason(passenger)
    if blocked is not None:
        job.status = CallJobStatus.CANCELLED
        job.last_error = blocked
        db.commit()
        return None

    if job.attempt_count >= job.max_attempts:
        job.status = CallJobStatus.FAILED
        job.last_error = "Retry limit reached before dialing."
        db.commit()
        return None

    new_count = db.execute(
        update(CallJob)
        .where(
            CallJob.id == job.id,
            CallJob.status == CallJobStatus.QUEUED,
            CallJob.attempt_count == job.attempt_count,
        )
        .values(
            status=CallJobStatus.DIALING,
            attempt_count=CallJob.attempt_count + 1,
            updated_at=attempt_time,
        )
        .returning(CallJob.attempt_count)
    ).scalar_one_or_none()
    if new_count is None:
        db.rollback()
        return None

    attempt = CallAttempt(
        id=f"att_{uuid4().hex}",
        job_id=job.id,
        attempt_number=new_count,
        provider=provider_name,
        status=CallStatus.RINGING,
        language=manifest.language,
        recipient_phone=passenger.phone_e164,
        is_test=False,
        started_at=attempt_time,
    )
    db.add(attempt)
    db.commit()

    return CallJobSnapshot(
        job_id=job.id,
        call_attempt_id=attempt.id,
        attempt_number=new_count,
        trip_id=job.trip_id,
        stop_id=job.stop_id,
        stop_name=job.stop.name,
        trip_route=job.trip.route_name,
        service_name=job.trip.service_name,
        bus_number=job.trip.bus_number,
        conductor_name=job.trip.conductor_name,
        manifest_passenger_id=job.manifest_passenger_id,
        passenger_name=passenger.name,
        phone_e164=passenger.phone_e164,
        language=manifest.language,
        is_test=False,
    )


def _retry_message(result: CallResult) -> str:
    if result.status == CallStatus.NO_ANSWER:
        return "No answer."
    return (result.error or "Call failed.")[:1000]


def _call_connected(attempt: CallAttempt, result: CallResult) -> bool:
    """True when the attempt got past ringing, so a retry would be a second call.

    A provider that reports a transport failure after the passenger answered
    would otherwise look like a pre-connect failure and be redialled. The
    strongest signal is that a webhook already moved the attempt to
    ``in_progress``; talk time is the fallback for a single final webhook.
    """
    if attempt.status == CallStatus.IN_PROGRESS:
        return True
    return max(0, result.duration_seconds) > 0


def _finish_attempt(
    db: Session,
    *,
    job_id: str,
    call_attempt_id: str,
    result: CallResult,
    now: datetime | None = None,
    commit: bool = True,
) -> JobOutcome:
    """Apply a provider result without ever moving a terminal state backwards."""
    finish_time = now or utcnow()
    attempt = db.get(CallAttempt, call_attempt_id)
    job = db.get(CallJob, job_id)
    if attempt is None or job is None:
        raise NotFoundError("Call attempt or job not found.")

    if attempt.status in TERMINAL_CALL_STATUSES:
        if commit:
            db.rollback()
        return JobOutcome(
            job_id=job.id,
            call_attempt_id=attempt.id,
            attempt_number=attempt.attempt_number,
            job_status=job.status,
            call_status=attempt.status,
            retry_scheduled=False,
            next_due_at=None,
        )

    if job.status != CallJobStatus.DIALING:
        # The kill switch or an operator cancelled the job while the provider
        # request was in flight. Never resurrect it.
        attempt.status = CallStatus.FAILED
        attempt.error_message = "Job was cancelled before its result was recorded."
        attempt.ended_at = finish_time
        if commit:
            db.commit()
        return JobOutcome(
            job_id=job.id,
            call_attempt_id=attempt.id,
            attempt_number=attempt.attempt_number,
            job_status=job.status,
            call_status=attempt.status,
            retry_scheduled=False,
            next_due_at=None,
        )

    call_status = result.status
    # Capture before the attempt status is overwritten below.
    connected = _call_connected(attempt, result)
    if call_status in PENDING_CALL_STATUSES:
        if not result.provider_call_id:
            call_status = CallStatus.FAILED
            result = CallResult(
                status=call_status,
                error="Provider accepted the call but returned no execution id.",
            )
        else:
            # Bolna accepted the call. Keep the job dialing until the final
            # webhook arrives; never create a second attempt in the meantime.
            attempt.status = call_status
            attempt.provider_call_id = result.provider_call_id
            attempt.summary = result.summary
            attempt.error_message = None
            job.last_error = None
            job.updated_at = finish_time
            if commit:
                db.commit()
            return JobOutcome(
                job_id=job.id,
                call_attempt_id=attempt.id,
                attempt_number=attempt.attempt_number,
                job_status=job.status,
                call_status=attempt.status,
                retry_scheduled=False,
                next_due_at=None,
            )

    if call_status not in TERMINAL_CALL_STATUSES:
        call_status = CallStatus.FAILED
        result = CallResult(
            status=call_status,
            provider_call_id=result.provider_call_id,
            error="Provider returned a non-terminal status.",
        )

    attempt.status = call_status
    attempt.provider_call_id = result.provider_call_id or attempt.provider_call_id
    attempt.ended_at = finish_time
    attempt.duration_seconds = max(0, result.duration_seconds)
    attempt.cost_amount = max(0.0, result.cost_amount)
    attempt.cost_currency = result.cost_currency
    attempt.summary = result.summary or attempt.summary
    attempt.error_message = result.error

    retry_scheduled = False
    next_due_at: datetime | None = None
    retryable = call_status in RETRYABLE_CALL_STATUSES and not (
        call_status == CallStatus.FAILED and connected
    )
    if call_status == CallStatus.COMPLETED:
        job.status = CallJobStatus.COMPLETED
        job.last_error = None
    elif call_status == CallStatus.DECLINED:
        # The call connected and the passenger declined the journey details.
        # Terminal: never redial.
        job.status = CallJobStatus.FAILED
        job.last_error = result.error or "Passenger declined the call."
    elif retryable and job.attempt_count < job.max_attempts:
        message = _retry_message(result)
        job.status = CallJobStatus.SCHEDULED
        job.due_at = finish_time + timedelta(minutes=RETRY_DELAY_MINUTES)
        job.last_error = f"{message} Retry scheduled."
        retry_scheduled = True
        next_due_at = job.due_at
    elif call_status == CallStatus.NO_ANSWER:
        job.status = CallJobStatus.NO_ANSWER
        job.last_error = "No answer after the final attempt."
    elif call_status == CallStatus.FAILED and connected:
        # The passenger picked up, so a retry would be a second call. That is
        # an ops decision, not an automatic one.
        job.status = CallJobStatus.FAILED
        job.last_error = (
            f"{_retry_message(result)} The passenger had already answered; "
            "not retried automatically."
        )
    else:
        job.status = CallJobStatus.FAILED
        job.last_error = _retry_message(result)

    job.updated_at = finish_time
    if commit:
        db.commit()
    return JobOutcome(
        job_id=job.id,
        call_attempt_id=attempt.id,
        attempt_number=attempt.attempt_number,
        job_status=job.status,
        call_status=attempt.status,
        retry_scheduled=retry_scheduled,
        next_due_at=next_due_at,
    )


def finish_attempt(
    db: Session,
    snapshot: CallJobSnapshot,
    result: CallResult,
    *,
    now: datetime | None = None,
) -> JobOutcome:
    return _finish_attempt(
        db,
        job_id=snapshot.job_id,
        call_attempt_id=snapshot.call_attempt_id,
        result=result,
        now=now,
    )


def finalize_live_attempt(
    db: Session,
    call_attempt_id: str,
    result: CallResult,
    *,
    now: datetime | None = None,
    commit: bool = True,
) -> JobOutcome:
    """Finalize an in-flight live attempt from a webhook in one transaction."""
    attempt = db.get(CallAttempt, call_attempt_id)
    if attempt is None:
        raise NotFoundError("Call attempt not found.")
    return _finish_attempt(
        db,
        job_id=attempt.job_id,
        call_attempt_id=attempt.id,
        result=result,
        now=now,
        commit=commit,
    )


def cancel_job(
    db: Session, job_id: str, *, reason: str = "Cancelled by operator"
) -> CallJobOut:
    job = _load_job(db, job_id)
    if job.status == CallJobStatus.DIALING:
        raise ConflictError("This call is already dialing and cannot be cancelled.")
    if job.status in TERMINAL_JOB_STATUSES:
        raise ConflictError(f"This job is already {job.status.value}.")
    if job.status not in (CallJobStatus.SCHEDULED, CallJobStatus.QUEUED):
        raise ConflictError("Only scheduled or queued jobs can be cancelled.")

    job.status = CallJobStatus.CANCELLED
    job.last_error = reason
    for attempt in job.attempts:
        if attempt.status not in TERMINAL_CALL_STATUSES:
            attempt.status = CallStatus.FAILED
            attempt.error_message = reason
            attempt.ended_at = utcnow()
    db.commit()
    return call_job_out(job)


def reschedule_now(db: Session, job_id: str) -> CallJobOut:
    """Move a scheduled call to the front of the queue.

    The ops workspace uses this to override the arrival timer.
    Only a job that has not been claimed by the worker can be moved; setting
    ``due_at`` to now keeps the normal claim path and its idempotency intact.
    """
    job = _load_job(db, job_id)
    if calls_paused(db):
        raise ConflictError("Calls are paused. Resume calls before dialling.")
    if job.status == CallJobStatus.QUEUED:
        raise ConflictError("This call is already queued for the next worker pass.")
    if job.status == CallJobStatus.DIALING:
        raise ConflictError("This call is already dialing.")
    if job.status != CallJobStatus.SCHEDULED:
        raise ConflictError(f"This job is already {job.status.value}.")

    now = utcnow()
    updated = db.execute(
        update(CallJob)
        .where(
            CallJob.id == job.id,
            CallJob.status == CallJobStatus.SCHEDULED,
        )
        .values(due_at=now, updated_at=now)
        .returning(CallJob.id)
    ).scalar_one_or_none()
    if updated is None:
        db.rollback()
        raise ConflictError("This call changed state before it could be rescheduled.")

    db.commit()
    db.expire_all()
    return call_job_out(_load_job(db, job_id))


def _cancel_queued_job(db: Session, job_id: str, *, reason: str, now: datetime) -> None:
    job = db.get(CallJob, job_id)
    if job is None or job.status != CallJobStatus.QUEUED:
        db.rollback()
        return
    job.status = CallJobStatus.CANCELLED
    job.last_error = reason
    job.updated_at = now
    db.commit()


def _abort_unstarted_dial(
    db: Session, snapshot: CallJobSnapshot, *, reason: str, now: datetime
) -> None:
    attempt = db.get(CallAttempt, snapshot.call_attempt_id)
    job = db.get(CallJob, snapshot.job_id)
    if attempt is not None and attempt.status not in TERMINAL_CALL_STATUSES:
        attempt.status = CallStatus.FAILED
        attempt.error_message = reason
        attempt.ended_at = now
    if job is not None and job.status == CallJobStatus.DIALING:
        job.status = CallJobStatus.CANCELLED
        job.last_error = reason
        job.updated_at = now
    db.commit()


def process_due_jobs(
    db: Session,
    provider: CallProvider,
    *,
    now: datetime | None = None,
    limit: int | None = None,
) -> list[JobOutcome]:
    """Claim and process one batch of due jobs.

    The attempt is committed before the provider call, so a crash after the
    commit is visible to recovery and can never silently redial the passenger.
    """
    batch_time = now or utcnow()
    claimed = claim_due_jobs(db, now=batch_time, limit=limit)
    outcomes: list[JobOutcome] = []

    for job_id in claimed:
        if calls_paused(db):
            _cancel_queued_job(
                db,
                job_id,
                reason="Kill switch: calls paused",
                now=batch_time,
            )
            continue

        snapshot = begin_attempt(
            db,
            job_id,
            now=batch_time,
            provider_name=provider.name,
        )
        if snapshot is None:
            continue

        if calls_paused(db):
            _abort_unstarted_dial(
                db,
                snapshot,
                reason="Kill switch: calls paused",
                now=batch_time,
            )
            continue

        request = CallRequest(
            call_attempt_id=snapshot.call_attempt_id,
            job_id=snapshot.job_id,
            trip_id=snapshot.trip_id,
            stop_id=snapshot.stop_id,
            stop_name=snapshot.stop_name,
            trip_route=snapshot.trip_route,
            service_name=snapshot.service_name,
            bus_number=snapshot.bus_number,
            conductor_name=snapshot.conductor_name,
            passenger_name=snapshot.passenger_name,
            phone_e164=snapshot.phone_e164,
            language=snapshot.language,
            attempt_number=snapshot.attempt_number,
            is_test=snapshot.is_test,
        )
        try:
            result = provider.place_call(request)
        except Exception as exc:  # noqa: BLE001 - provider boundary must not kill the worker
            result = CallResult(
                status=CallStatus.FAILED,
                error=f"Provider error: {exc}"[:1000],
            )

        if result.provider_call_id:
            # Persist the provider id before applying the result so a worker
            # crash cannot orphan a call that Bolna already accepted.
            attempt = db.get(CallAttempt, snapshot.call_attempt_id)
            if attempt is not None and attempt.provider_call_id is None:
                attempt.provider_call_id = result.provider_call_id
                if result.status in PENDING_CALL_STATUSES:
                    attempt.status = result.status
                db.commit()

        outcomes.append(
            finish_attempt(
                db,
                snapshot,
                result,
                now=(now if now is not None else utcnow()),
            )
        )

    return outcomes


def recover_stale_jobs(
    db: Session, *, now: datetime | None = None, stale_seconds: int | None = None
) -> dict[str, int]:
    """Recover work interrupted by a worker restart.

    A claimed-but-not-started job is safe to requeue. A job already marked
    dialing is failed instead of redialled, because the provider may have
    accepted the first request. This is the restart-duplicate guard.
    """
    recovery_time = now or utcnow()
    stale_after = (
        stale_seconds if stale_seconds is not None else settings.worker_stale_seconds
    )
    cutoff = recovery_time - timedelta(seconds=stale_after)
    failed = 0

    queued = list(
        db.scalars(
            select(CallJob).where(
                CallJob.status == CallJobStatus.QUEUED,
                CallJob.updated_at <= cutoff,
            )
        ).all()
    )
    for job in queued:
        job.status = CallJobStatus.SCHEDULED
        job.last_error = "Worker restarted before dial; requeued."
    requeued = len(queued)

    dialing = list(
        db.scalars(
            select(CallJob)
            .where(
                CallJob.status == CallJobStatus.DIALING,
                CallJob.updated_at <= cutoff,
            )
            .options(selectinload(CallJob.attempts))
        ).all()
    )
    for job in dialing:
        latest = max(job.attempts, key=lambda row: row.attempt_number, default=None)
        if (
            latest is not None
            and latest.provider_call_id
            and latest.status in PENDING_CALL_STATUSES
        ):
            # A live call is still with the provider. Leave it alone until the
            # live-call window expires; only then treat the missing webhook as
            # a failed attempt.
            anchor = latest.started_at or job.updated_at
            if (
                recovery_time - anchor
            ).total_seconds() < settings.worker_live_stale_seconds:
                continue
            latest.status = CallStatus.FAILED
            latest.error_message = "Live call did not receive a final webhook."
            latest.ended_at = recovery_time
            job.status = CallJobStatus.FAILED
            job.last_error = latest.error_message
            job.updated_at = recovery_time
            failed += 1
            continue
        if latest is not None and latest.status in TERMINAL_CALL_STATUSES:
            # The attempt committed but the job update did not. Reconcile to the
            # attempt instead of regressing a terminal call.
            if latest.status == CallStatus.COMPLETED:
                job.status = CallJobStatus.COMPLETED
                job.last_error = None
            elif latest.status == CallStatus.NO_ANSWER:
                job.status = CallJobStatus.NO_ANSWER
                job.last_error = latest.error_message
            else:
                job.status = CallJobStatus.FAILED
                job.last_error = latest.error_message
        else:
            if latest is not None:
                latest.status = CallStatus.FAILED
                latest.error_message = (
                    "Worker restarted during dial; not retried automatically."
                )
                latest.ended_at = recovery_time
            job.status = CallJobStatus.FAILED
            job.last_error = "Worker restarted during dial; not retried automatically."
            failed += 1
        job.updated_at = recovery_time

    if queued or dialing:
        db.commit()
    else:
        db.rollback()
    return {"requeued": requeued, "failed": failed}


def touch_heartbeat(
    db: Session,
    *,
    status: str,
    now: datetime | None = None,
    min_interval: float = 0.0,
) -> WorkerHealthOut:
    heartbeat = db.get(WorkerHeartbeat, "worker")
    seen_at = now or utcnow()
    if heartbeat is None:
        heartbeat = WorkerHeartbeat(
            id="worker",
            last_seen_at=seen_at,
            version="0.1.0",
            status=status,
        )
        db.add(heartbeat)
    else:
        age = max(0.0, (seen_at - heartbeat.last_seen_at).total_seconds())
        if min_interval > 0 and heartbeat.status == status and age < min_interval:
            # Keep hosted-database writes low during an idle poll loop.
            return WorkerHealthOut(
                status=heartbeat.status,
                ready=heartbeat.status in READY_WORKER_STATUSES,
                last_seen_at=heartbeat.last_seen_at,
                age_seconds=round(age, 1),
                version=heartbeat.version,
            )
        heartbeat.last_seen_at = seen_at
        heartbeat.status = status
    db.commit()
    return WorkerHealthOut(
        status=heartbeat.status,
        ready=heartbeat.status in READY_WORKER_STATUSES,
        last_seen_at=heartbeat.last_seen_at,
        age_seconds=0.0,
        version=heartbeat.version,
    )


def worker_health(
    db: Session,
    *,
    now: datetime | None = None,
    stale_seconds: int | None = None,
) -> WorkerHealthOut:
    check_time = now or utcnow()
    stale_after = (
        stale_seconds
        if stale_seconds is not None
        else settings.worker_heartbeat_stale_seconds
    )
    heartbeat = db.get(WorkerHeartbeat, "worker")
    if heartbeat is None:
        return WorkerHealthOut(
            status="missing",
            ready=False,
            last_seen_at=None,
            age_seconds=None,
            version=None,
        )
    age = max(0.0, (check_time - heartbeat.last_seen_at).total_seconds())
    return WorkerHealthOut(
        status=heartbeat.status,
        ready=age <= stale_after and heartbeat.status in READY_WORKER_STATUSES,
        last_seen_at=heartbeat.last_seen_at,
        age_seconds=round(age, 1),
        version=heartbeat.version,
    )
