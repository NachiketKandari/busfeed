from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ..config import settings
from ..domain.enums import (
    AlertSeverity,
    AlertSource,
    AlertStatus,
    AlertType,
    CallJobStatus,
    ExceptionType,
    StopEventType,
    StopStatus,
    TripStatus,
)
from ..domain.errors import ConflictError, NotFoundError
from ..domain.models import (
    Alert,
    CallJob,
    ManifestPassenger,
    PilotAllowlist,
    StopEvent,
    Trip,
    TripStop,
)
from ..domain.policy import CONDUCTOR_ALERT_LIMIT, MAX_CALL_ATTEMPTS
from ..domain.schemas import (
    AlertAcknowledge,
    AlertCreate,
    ArrivalResult,
    ConductorAlertOut,
    ConductorExceptionOut,
    ConductorStopOut,
    ConductorTripOut,
    ExceptionCreate,
    ExceptionResult,
    ManifestSummaryOut,
)
from ..timeutils import utcnow
from .pilot import calls_paused

_JOB_QUEUED_STATUSES = (
    CallJobStatus.SCHEDULED,
    CallJobStatus.QUEUED,
    CallJobStatus.DIALING,
)
_JOB_FAILED_STATUSES = (CallJobStatus.NO_ANSWER, CallJobStatus.FAILED)


def _load_trip(db: Session, trip_id: str) -> Trip:
    trip = db.scalar(
        select(Trip).where(Trip.id == trip_id).options(selectinload(Trip.stops))
    )
    if trip is None:
        raise NotFoundError("Trip not found.")
    return trip


def _trip_and_stop(db: Session, trip_id: str, stop_id: str) -> tuple[Trip, TripStop]:
    trip = _load_trip(db, trip_id)
    stop = next((row for row in trip.stops if row.id == stop_id), None)
    if stop is None:
        raise NotFoundError("Stop not found for this trip.")
    return trip, stop


def _active_allowlist(db: Session) -> set[str]:
    return set(
        db.scalars(
            select(PilotAllowlist.phone_e164).where(PilotAllowlist.active.is_(True))
        ).all()
    )


def _job_counts(db: Session, trip_id: str) -> dict[str, dict[CallJobStatus, int]]:
    rows = db.execute(
        select(CallJob.stop_id, CallJob.status, func.count(CallJob.id))
        .where(CallJob.trip_id == trip_id)
        .group_by(CallJob.stop_id, CallJob.status)
    ).all()
    counts: dict[str, dict[CallJobStatus, int]] = {}
    for stop_id, status, count in rows:
        status_value = (
            status if isinstance(status, CallJobStatus) else CallJobStatus(status)
        )
        counts.setdefault(stop_id, {})[status_value] = int(count)
    return counts


def _alert_out(alert: Alert) -> ConductorAlertOut:
    stop = alert.stop
    manifest = alert.manifest_passenger
    passenger = manifest.passenger if manifest else None
    return ConductorAlertOut(
        id=alert.id,
        type=alert.type,
        severity=alert.severity,
        status=alert.status,
        source=alert.source,
        message=alert.message,
        trip_id=alert.trip_id,
        stop_id=alert.stop_id,
        stop_name=stop.name if stop else None,
        passenger_id=passenger.id if passenger else None,
        passenger_name=passenger.name if passenger else None,
        seat=manifest.seat if manifest else None,
        still_onboard=alert.still_onboard,
        created_at=alert.created_at,
        acknowledged_at=alert.acknowledged_at,
        acknowledged_by=alert.acknowledged_by,
    )


def _exception_out(event: StopEvent, stop_name: str) -> ConductorExceptionOut:
    if event.exception_type is None:
        raise ValueError("Exception event is missing its exception type.")
    return ConductorExceptionOut(
        id=event.id,
        stop_id=event.stop_id,
        stop_name=stop_name,
        exception_type=event.exception_type,
        note=event.note,
        created_by=event.created_by,
        created_at=event.created_at,
    )


def _trip_view(db: Session, trip: Trip) -> ConductorTripOut:
    stops = sorted(trip.stops, key=lambda row: row.sequence)
    stop_names = {stop.id: stop.name for stop in stops}
    manifest = db.scalars(
        select(ManifestPassenger)
        .where(ManifestPassenger.trip_id == trip.id)
        .options(selectinload(ManifestPassenger.passenger))
    ).all()
    allowlist = _active_allowlist(db)
    job_counts = _job_counts(db, trip.id)

    exception_rows = db.scalars(
        select(StopEvent)
        .where(
            StopEvent.trip_id == trip.id,
            StopEvent.event_type == StopEventType.EXCEPTION,
        )
        .order_by(StopEvent.created_at.desc())
        .limit(50)
    ).all()
    exceptions = [
        _exception_out(event, stop_names.get(event.stop_id, "Unknown stop"))
        for event in exception_rows
    ]
    exceptions_by_stop: dict[str, list[ConductorExceptionOut]] = {}
    for event in exceptions:
        exceptions_by_stop.setdefault(event.stop_id, []).append(event)

    alert_rows = db.scalars(
        select(Alert)
        .where(Alert.trip_id == trip.id, Alert.status != AlertStatus.RESOLVED)
        .order_by(Alert.created_at.desc())
        .limit(CONDUCTOR_ALERT_LIMIT)
        .options(
            selectinload(Alert.stop),
            selectinload(Alert.manifest_passenger).selectinload(
                ManifestPassenger.passenger
            ),
        )
    ).all()
    alerts = [_alert_out(alert) for alert in alert_rows]

    destinations = Counter(row.destination_stop_id for row in manifest)
    live_testers = [row for row in manifest if row.passenger.is_live_tester]
    last_served = max(
        (stop.sequence for stop in stops if stop.status != StopStatus.PENDING),
        default=0,
    )
    next_stop = next(
        (
            stop
            for stop in stops
            if stop.status == StopStatus.PENDING and stop.sequence > last_served
        ),
        None,
    )

    stop_views: list[ConductorStopOut] = []
    for stop in stops:
        counts = job_counts.get(stop.id, {})
        queued = sum(counts.get(status, 0) for status in _JOB_QUEUED_STATUSES)
        failed = sum(counts.get(status, 0) for status in _JOB_FAILED_STATUSES)
        stop_views.append(
            ConductorStopOut(
                id=stop.id,
                sequence=stop.sequence,
                name=stop.name,
                scheduled_arrival_at=stop.scheduled_arrival_at,
                actual_arrival_at=stop.actual_arrival_at,
                status=stop.status,
                passengers_destined=destinations.get(stop.id, 0),
                calls_queued=queued,
                calls_completed=counts.get(CallJobStatus.COMPLETED, 0),
                calls_failed=failed,
                exceptions=exceptions_by_stop.get(stop.id, []),
                is_next=next_stop is not None and stop.id == next_stop.id,
            )
        )

    return ConductorTripOut(
        id=trip.id,
        route=trip.route_name,
        service=trip.service_name,
        bus_number=trip.bus_number,
        conductor=trip.conductor_name,
        service_date=trip.service_date,
        status=trip.status,
        calls_paused=calls_paused(db),
        next_stop_id=next_stop.id if next_stop else None,
        stops=stop_views,
        alerts=alerts,
        exceptions=exceptions,
        manifest=ManifestSummaryOut(
            total=len(manifest),
            live_testers=len(live_testers),
            allowlisted_live_testers=sum(
                1 for row in live_testers if row.passenger.phone_e164 in allowlist
            ),
        ),
        server_time=utcnow(),
    )


def current_trip_view(db: Session) -> ConductorTripOut:
    for status in (TripStatus.IN_PROGRESS, TripStatus.SCHEDULED, TripStatus.COMPLETED):
        trip = db.scalar(
            select(Trip)
            .where(Trip.status == status)
            .order_by(Trip.service_date.desc(), Trip.scheduled_start_at.desc())
            .limit(1)
            .options(selectinload(Trip.stops))
        )
        if trip is not None:
            return _trip_view(db, trip)
    raise NotFoundError("No active trip.")


def trip_view(db: Session, trip_id: str) -> ConductorTripOut:
    return _trip_view(db, _load_trip(db, trip_id))


def _queue_jobs(
    db: Session,
    trip: Trip,
    stop: TripStop,
    now: datetime,
    allowlist: set[str],
) -> int:
    if not allowlist:
        return 0

    manifest = db.scalars(
        select(ManifestPassenger)
        .where(
            ManifestPassenger.trip_id == trip.id,
            ManifestPassenger.destination_stop_id == stop.id,
        )
        .options(selectinload(ManifestPassenger.passenger))
    ).all()
    eligible = [
        row
        for row in manifest
        if row.passenger.is_live_tester and row.passenger.phone_e164 in allowlist
    ]
    if not eligible:
        return 0

    existing = set(
        db.scalars(
            select(CallJob.manifest_passenger_id).where(
                CallJob.trip_id == trip.id,
                CallJob.stop_id == stop.id,
            )
        ).all()
    )
    due_at = now + timedelta(minutes=max(0, settings.call_delay_minutes))
    jobs = [
        CallJob(
            id=f"job_{uuid4().hex}",
            trip_id=trip.id,
            stop_id=stop.id,
            manifest_passenger_id=row.id,
            status=CallJobStatus.SCHEDULED,
            due_at=due_at,
            attempt_count=0,
            max_attempts=MAX_CALL_ATTEMPTS,
        )
        for row in eligible
        if row.id not in existing
    ]
    if jobs:
        db.add_all(jobs)
    return len(jobs)


def mark_arrival(db: Session, trip_id: str, stop_id: str) -> ArrivalResult:
    trip, stop = _trip_and_stop(db, trip_id, stop_id)

    if stop.status in (StopStatus.ARRIVED, StopStatus.DEPARTED):
        view = _trip_view(db, trip)
        stop_view = next(row for row in view.stops if row.id == stop.id)
        return ArrivalResult(
            trip_id=trip.id,
            stop_id=stop.id,
            stop_name=stop.name,
            already_arrived=True,
            calls_paused=view.calls_paused,
            jobs_created=0,
            jobs_queued=stop_view.calls_queued,
            message=f"{stop.name} was already marked arrived.",
            trip=view,
        )

    if trip.status in (TripStatus.COMPLETED, TripStatus.CANCELLED):
        raise ConflictError("This trip is already closed.")

    now = utcnow()
    for other in trip.stops:
        if other.sequence < stop.sequence and other.status == StopStatus.ARRIVED:
            other.status = StopStatus.DEPARTED
            other.departed_at = now

    stop.status = StopStatus.ARRIVED
    stop.actual_arrival_at = now
    stop.departed_at = None
    trip.status = TripStatus.IN_PROGRESS
    if trip.actual_start_at is None:
        trip.actual_start_at = now
    if stop.sequence == max(row.sequence for row in trip.stops):
        trip.status = TripStatus.COMPLETED
        trip.completed_at = now

    db.add(
        StopEvent(
            id=f"evt_{uuid4().hex}",
            trip_id=trip.id,
            stop_id=stop.id,
            event_type=StopEventType.ARRIVAL,
            note=f"Arrived {stop.name}",
            created_by=trip.conductor_name,
            created_at=now,
        )
    )

    paused = calls_paused(db)
    jobs_created = (
        0 if paused else _queue_jobs(db, trip, stop, now, _active_allowlist(db))
    )
    db.commit()

    view = _trip_view(db, trip)
    stop_view = next(row for row in view.stops if row.id == stop.id)
    if paused:
        message = "Arrival recorded. Calls are paused; no calls were queued."
    elif jobs_created:
        message = (
            f"Arrival recorded. {jobs_created} call"
            f"{'s' if jobs_created != 1 else ''} queued for "
            f"{max(0, settings.call_delay_minutes)} minutes from now."
        )
    else:
        message = (
            "Arrival recorded. No allowlisted live testers were destined for this stop."
        )

    return ArrivalResult(
        trip_id=trip.id,
        stop_id=stop.id,
        stop_name=stop.name,
        already_arrived=False,
        calls_paused=view.calls_paused,
        jobs_created=jobs_created,
        jobs_queued=stop_view.calls_queued,
        message=message,
        trip=view,
    )


def add_exception(
    db: Session, trip_id: str, stop_id: str, payload: ExceptionCreate
) -> ExceptionResult:
    trip, stop = _trip_and_stop(db, trip_id, stop_id)
    now = utcnow()
    event = StopEvent(
        id=f"evt_{uuid4().hex}",
        trip_id=trip.id,
        stop_id=stop.id,
        event_type=StopEventType.EXCEPTION,
        exception_type=payload.exception_type,
        note=payload.note,
        created_by=trip.conductor_name,
        created_at=now,
    )
    db.add(event)

    alert: Alert | None = None
    if payload.exception_type == ExceptionType.SAFETY_MEDICAL:
        alert = Alert(
            id=f"alt_{uuid4().hex}",
            trip_id=trip.id,
            stop_id=stop.id,
            source=AlertSource.CONDUCTOR,
            type=AlertType.SAFETY,
            severity=AlertSeverity.URGENT,
            status=AlertStatus.OPEN,
            message=payload.note or f"Safety or medical issue reported at {stop.name}.",
            created_at=now,
        )
        db.add(alert)

    db.commit()
    return ExceptionResult(
        exception=_exception_out(event, stop.name),
        alert=_alert_out(alert) if alert else None,
    )


def create_alert(db: Session, trip_id: str, payload: AlertCreate) -> ConductorAlertOut:
    trip = _load_trip(db, trip_id)

    if payload.stop_id is not None and all(
        stop.id != payload.stop_id for stop in trip.stops
    ):
        raise NotFoundError("Stop not found for this trip.")

    if payload.manifest_passenger_id is not None:
        manifest = db.get(ManifestPassenger, payload.manifest_passenger_id)
        if manifest is None or manifest.trip_id != trip.id:
            raise NotFoundError("Passenger not found for this trip.")

    alert_type = AlertType(payload.type.value)
    severity = (
        AlertSeverity.URGENT if alert_type == AlertType.SAFETY else payload.severity
    )
    alert = Alert(
        id=f"alt_{uuid4().hex}",
        trip_id=trip.id,
        stop_id=payload.stop_id,
        manifest_passenger_id=payload.manifest_passenger_id,
        source=AlertSource.CONDUCTOR,
        type=alert_type,
        severity=severity,
        status=AlertStatus.OPEN,
        message=payload.message,
        created_at=utcnow(),
    )
    db.add(alert)
    db.commit()
    return _alert_out(alert)


def acknowledge_alert(
    db: Session, alert_id: str, payload: AlertAcknowledge
) -> ConductorAlertOut:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise NotFoundError("Alert not found.")
    if alert.status == AlertStatus.RESOLVED:
        raise ConflictError("Resolved alerts cannot be acknowledged.")
    if alert.status == AlertStatus.OPEN:
        alert.status = AlertStatus.ACKNOWLEDGED
        alert.acknowledged_by = payload.acknowledged_by
        alert.acknowledged_at = utcnow()
        db.commit()
    return _alert_out(alert)
