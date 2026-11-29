from __future__ import annotations

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from uuid import uuid4

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from ..domain.enums import (
    AlertSeverity,
    AlertStatus,
    CallJobStatus,
    CallStatus,
    IssueCategory,
    IssueNoteKind,
    IssueSeverity,
    IssueStatus,
    Language,
    StopEventType,
    StopStatus,
)
from ..domain.errors import ConflictError, NotFoundError
from ..domain.models import (
    Alert,
    CallAttempt,
    CallFeedback,
    CallJob,
    Issue,
    IssueNote,
    ManifestPassenger,
    PilotAllowlist,
    StopEvent,
    Trip,
    TripStop,
)
from ..domain.ops_schemas import (
    OpsAlertOut,
    OpsCallAttemptOut,
    OpsCallJobOut,
    OpsFeedbackBriefOut,
    OpsFeedbackDetailOut,
    OpsFeedbackSummaryOut,
    OpsHomeOut,
    OpsHomeStatsOut,
    OpsIssueBriefOut,
    OpsIssueDetailOut,
    OpsIssueListItemOut,
    OpsIssueNoteOut,
    OpsIssueUpdate,
    OpsIssueUpdateResult,
    OpsManifestRowOut,
    OpsPersonOut,
    OpsStopRefOut,
    OpsToolEventOut,
    OpsTripDetailOut,
    OpsTripListItemOut,
    OpsTripRefOut,
    OpsTripStopOut,
    OpsTurnOut,
)
from ..domain.schemas import ConductorExceptionOut
from ..models import Passenger
from ..timeutils import IST, as_ist, mask_phone, utcnow
from .call_jobs import worker_health
from .pilot import calls_paused, pilot_status

OPS_ACTOR = "Ops Lead"


def _ist_day_start(value: date) -> datetime:
    return (
        datetime.combine(value, time.min, tzinfo=IST)
        .astimezone(UTC)
        .replace(tzinfo=None)
    )
_ACTIVE_JOB_STATUSES = (
    CallJobStatus.SCHEDULED,
    CallJobStatus.QUEUED,
    CallJobStatus.DIALING,
)
_FAILED_JOB_STATUSES = (CallJobStatus.NO_ANSWER, CallJobStatus.FAILED)


def _next_stop(trip: Trip) -> TripStop | None:
    stops = sorted(trip.stops, key=lambda row: row.sequence)
    last_served = max(
        (stop.sequence for stop in stops if stop.status != StopStatus.PENDING),
        default=0,
    )
    return next(
        (
            stop
            for stop in stops
            if stop.status == StopStatus.PENDING and stop.sequence > last_served
        ),
        None,
    )


def _trip_ref(trip: Trip) -> OpsTripRefOut:
    next_stop = _next_stop(trip)
    return OpsTripRefOut(
        id=trip.id,
        route=trip.route_name,
        service=trip.service_name,
        bus_number=trip.bus_number,
        conductor=trip.conductor_name,
        service_date=trip.service_date,
        status=trip.status,
        next_stop_name=next_stop.name if next_stop else None,
    )


def _stop_ref(stop: TripStop) -> OpsStopRefOut:
    return OpsStopRefOut(
        id=stop.id,
        sequence=stop.sequence,
        name=stop.name,
        status=stop.status,
    )


def _person(manifest: ManifestPassenger) -> tuple[str, str, str, str | None]:
    passenger = manifest.passenger
    return (
        passenger.id,
        passenger.name,
        mask_phone(passenger.phone_e164),
        manifest.seat,
    )


def _alert_out(alert: Alert) -> OpsAlertOut:
    stop = alert.stop
    manifest = alert.manifest_passenger
    passenger = manifest.passenger if manifest else None
    return OpsAlertOut(
        id=alert.id,
        type=alert.type,
        severity=alert.severity,
        status=alert.status,
        source=alert.source,
        message=alert.message,
        trip_id=alert.trip_id,
        trip_route=alert.trip.route_name,
        stop_id=alert.stop_id,
        stop_name=stop.name if stop else None,
        passenger_id=passenger.id if passenger else None,
        passenger_name=passenger.name if passenger else None,
        seat=manifest.seat if manifest else None,
        still_onboard=alert.still_onboard,
        reported_stop_name=alert.reported_stop_name,
        created_at=alert.created_at,
        acknowledged_at=alert.acknowledged_at,
        acknowledged_by=alert.acknowledged_by,
        resolved_at=alert.resolved_at,
    )


def _issue_brief(issue: Issue) -> OpsIssueBriefOut:
    return OpsIssueBriefOut(
        id=issue.id,
        category=issue.category,
        severity=issue.severity,
        status=issue.status,
        description=issue.description,
        owner_name=issue.owner_name,
        created_at=issue.created_at,
        resolved_at=issue.resolved_at,
    )


def _feedback_brief(feedback: CallFeedback) -> OpsFeedbackBriefOut:
    return OpsFeedbackBriefOut(
        overall_rating=feedback.overall_rating,
        feedback_note=feedback.feedback_note,
        stop_confirmed=feedback.stop_confirmed,
        reported_stop_name=feedback.reported_stop_name,
        reached_safely=feedback.reached_safely,
        safety_detail=feedback.safety_detail,
        callback_requested=feedback.callback_requested,
        source=feedback.source,
        created_at=feedback.created_at,
    )


def _turn_out(turn) -> OpsTurnOut:
    return OpsTurnOut(
        sequence=turn.sequence,
        speaker=turn.speaker,
        text=turn.text,
        language=turn.language,
        at_ms=turn.at_ms,
    )


def _tool_event_out(event) -> OpsToolEventOut:
    return OpsToolEventOut(
        id=event.id,
        tool=event.tool,
        source=event.source,
        latency_ms=event.latency_ms,
        error=event.error,
        created_at=event.created_at,
    )


def _feedback_summary(feedback: CallFeedback) -> OpsFeedbackSummaryOut:
    attempt = feedback.call_attempt
    job = attempt.job
    trip = job.trip
    stop = job.stop
    manifest = job.manifest_passenger
    passenger = manifest.passenger
    issue = attempt.issue
    return OpsFeedbackSummaryOut(
        call_id=attempt.id,
        trip_id=trip.id,
        trip_route=trip.route_name,
        trip_service=trip.service_name,
        passenger_id=passenger.id,
        passenger_name=passenger.name,
        passenger_phone_masked=mask_phone(passenger.phone_e164),
        seat=manifest.seat,
        language=attempt.language,
        stop_id=stop.id,
        stop_name=stop.name,
        overall_rating=feedback.overall_rating,
        feedback_note=feedback.feedback_note,
        stop_confirmed=feedback.stop_confirmed,
        reported_stop_name=feedback.reported_stop_name,
        reached_safely=feedback.reached_safely,
        callback_requested=feedback.callback_requested,
        source=feedback.source,
        issue_id=issue.id if issue else None,
        issue_category=issue.category if issue else None,
        issue_severity=issue.severity if issue else None,
        issue_status=issue.status if issue else None,
        created_at=feedback.created_at,
        call_status=attempt.status,
        provider=attempt.provider,
    )


def _feedback_query():
    return select(CallFeedback).options(
        selectinload(CallFeedback.call_attempt)
        .selectinload(CallAttempt.job)
        .selectinload(CallJob.trip)
        .selectinload(Trip.stops),
        selectinload(CallFeedback.call_attempt)
        .selectinload(CallAttempt.job)
        .selectinload(CallJob.stop),
        selectinload(CallFeedback.call_attempt)
        .selectinload(CallAttempt.job)
        .selectinload(CallJob.manifest_passenger)
        .selectinload(ManifestPassenger.passenger),
        selectinload(CallFeedback.call_attempt).selectinload(CallAttempt.issue),
        selectinload(CallFeedback.call_attempt).selectinload(CallAttempt.turns),
        selectinload(CallFeedback.call_attempt).selectinload(CallAttempt.tool_events),
        selectinload(CallFeedback.call_attempt)
        .selectinload(CallAttempt.alerts)
        .selectinload(Alert.trip),
        selectinload(CallFeedback.call_attempt)
        .selectinload(CallAttempt.alerts)
        .selectinload(Alert.stop),
        selectinload(CallFeedback.call_attempt)
        .selectinload(CallAttempt.alerts)
        .selectinload(Alert.manifest_passenger)
        .selectinload(ManifestPassenger.passenger),
    )


def list_feedback(
    db: Session,
    *,
    limit: int = 50,
    offset: int = 0,
    rating: int | None = None,
    max_rating: int | None = None,
    language: Language | None = None,
    has_issue: bool | None = None,
    stop_id: str | None = None,
    has_note: bool | None = None,
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[OpsFeedbackSummaryOut]:
    query = _feedback_query().order_by(CallFeedback.created_at.desc())
    if rating is not None:
        query = query.where(CallFeedback.overall_rating == rating)
    if max_rating is not None:
        query = query.where(CallFeedback.overall_rating <= max_rating)
    if language is not None:
        query = query.where(
            CallFeedback.call_attempt.has(CallAttempt.language == language)
        )
    if q and (needle := q.strip()):
        like = f"%{needle}%"
        query = query.where(
            or_(
                CallFeedback.feedback_note.ilike(like),
                CallFeedback.call_attempt.has(
                    CallAttempt.job.has(
                        CallJob.manifest_passenger.has(
                            ManifestPassenger.passenger.has(
                                Passenger.name.ilike(like)
                            )
                        )
                    )
                ),
                CallFeedback.call_attempt.has(
                    CallAttempt.job.has(CallJob.stop.has(TripStop.name.ilike(like)))
                ),
                CallFeedback.call_attempt.has(
                    CallAttempt.job.has(CallJob.trip.has(Trip.route_name.ilike(like)))
                ),
            )
        )
    if date_from is not None:
        query = query.where(CallFeedback.created_at >= _ist_day_start(date_from))
    if date_to is not None:
        query = query.where(
            CallFeedback.created_at < _ist_day_start(date_to + timedelta(days=1))
        )
    if has_issue is not None:
        issue_exists = (
            select(Issue.id)
            .where(Issue.call_attempt_id == CallFeedback.call_attempt_id)
            .exists()
        )
        query = query.where(issue_exists if has_issue else ~issue_exists)
    if stop_id:
        query = query.where(
            CallFeedback.call_attempt.has(
                CallAttempt.job.has(CallJob.stop_id == stop_id)
            )
        )
    if has_note is not None:
        if has_note:
            query = query.where(
                CallFeedback.feedback_note.is_not(None),
                CallFeedback.feedback_note != "",
            )
        else:
            query = query.where(
                or_(
                    CallFeedback.feedback_note.is_(None),
                    CallFeedback.feedback_note == "",
                )
            )
    rows = db.scalars(query.limit(limit).offset(offset)).all()
    return [_feedback_summary(row) for row in rows]


def _load_feedback(db: Session, call_id: str) -> CallFeedback:
    feedback = db.scalar(
        _feedback_query().where(CallFeedback.call_attempt_id == call_id)
    )
    if feedback is None:
        raise NotFoundError("Feedback not found for this call.")
    return feedback


def feedback_detail(db: Session, call_id: str) -> OpsFeedbackDetailOut:
    feedback = _load_feedback(db, call_id)
    summary = _feedback_summary(feedback)
    attempt = feedback.call_attempt
    job = attempt.job
    trip = job.trip
    stop = job.stop
    return OpsFeedbackDetailOut(
        **summary.model_dump(),
        trip=_trip_ref(trip),
        stop=_stop_ref(stop),
        conductor=trip.conductor_name,
        bus_number=trip.bus_number,
        duration_seconds=attempt.duration_seconds,
        transcript=[
            _turn_out(turn)
            for turn in sorted(attempt.turns, key=lambda row: row.sequence)
        ],
        issue=_issue_brief(attempt.issue) if attempt.issue else None,
        alerts=[_alert_out(alert) for alert in attempt.alerts],
        tool_events=[
            _tool_event_out(event)
            for event in sorted(attempt.tool_events, key=lambda row: row.id)
        ],
    )


def _issue_query():
    return select(Issue).options(
        selectinload(Issue.trip),
        selectinload(Issue.stop),
        selectinload(Issue.manifest_passenger).selectinload(
            ManifestPassenger.passenger
        ),
    )


def _issue_list_item(issue: Issue) -> OpsIssueListItemOut:
    manifest = issue.manifest_passenger
    passenger_id, passenger_name, _phone, seat = _person(manifest)
    return OpsIssueListItemOut(
        id=issue.id,
        trip_id=issue.trip_id,
        trip_route=issue.trip.route_name,
        stop_id=issue.stop_id,
        stop_name=issue.stop.name,
        passenger_id=passenger_id,
        passenger_name=passenger_name,
        seat=seat or "",
        category=issue.category,
        severity=issue.severity,
        status=issue.status,
        description=issue.description,
        owner_name=issue.owner_name,
        resolution_note=issue.resolution_note,
        created_at=issue.created_at,
        resolved_at=issue.resolved_at,
        call_id=issue.call_attempt_id,
    )


def list_issues(
    db: Session,
    *,
    status: IssueStatus | None = None,
    category: IssueCategory | None = None,
    severity: IssueSeverity | None = None,
    owner: str | None = None,
    unassigned: bool | None = None,
    q: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[OpsIssueListItemOut]:
    status_rank = case(
        (Issue.status == IssueStatus.OPEN, 0),
        (Issue.status == IssueStatus.IN_REVIEW, 1),
        else_=2,
    )
    severity_rank = case(
        (Issue.severity == IssueSeverity.CRITICAL, 0),
        (Issue.severity == IssueSeverity.HIGH, 1),
        (Issue.severity == IssueSeverity.MEDIUM, 2),
        else_=3,
    )
    query = (
        _issue_query()
        .order_by(status_rank, severity_rank, Issue.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if status is not None:
        query = query.where(Issue.status == status)
    if category is not None:
        query = query.where(Issue.category == category)
    if severity is not None:
        query = query.where(Issue.severity == severity)
    if unassigned:
        query = query.where(or_(Issue.owner_name.is_(None), Issue.owner_name == ""))
    elif owner and (needle := owner.strip()):
        query = query.where(Issue.owner_name == needle)
    if q and (needle := q.strip()):
        like = f"%{needle}%"
        query = query.where(
            or_(
                Issue.description.ilike(like),
                Issue.stop.has(TripStop.name.ilike(like)),
                Issue.manifest_passenger.has(
                    ManifestPassenger.passenger.has(Passenger.name.ilike(like))
                ),
                Issue.trip.has(Trip.route_name.ilike(like)),
            )
        )
    if date_from is not None:
        query = query.where(Issue.created_at >= _ist_day_start(date_from))
    if date_to is not None:
        query = query.where(
            Issue.created_at < _ist_day_start(date_to + timedelta(days=1))
        )
    return [_issue_list_item(issue) for issue in db.scalars(query).all()]


def _load_issue(db: Session, issue_id: str) -> Issue:
    issue = db.scalar(
        _issue_query()
        .where(Issue.id == issue_id)
        .options(
            selectinload(Issue.notes),
            selectinload(Issue.call_attempt)
            .selectinload(CallAttempt.job)
            .selectinload(CallJob.trip)
            .selectinload(Trip.stops),
            selectinload(Issue.call_attempt)
            .selectinload(CallAttempt.job)
            .selectinload(CallJob.stop),
            selectinload(Issue.call_attempt)
            .selectinload(CallAttempt.job)
            .selectinload(CallJob.manifest_passenger)
            .selectinload(ManifestPassenger.passenger),
            selectinload(Issue.call_attempt).selectinload(CallAttempt.feedback),
            selectinload(Issue.call_attempt).selectinload(CallAttempt.turns),
            selectinload(Issue.call_attempt)
            .selectinload(CallAttempt.alerts)
            .selectinload(Alert.trip),
            selectinload(Issue.call_attempt)
            .selectinload(CallAttempt.alerts)
            .selectinload(Alert.stop),
            selectinload(Issue.call_attempt)
            .selectinload(CallAttempt.alerts)
            .selectinload(Alert.manifest_passenger)
            .selectinload(ManifestPassenger.passenger),
        )
    )
    if issue is None:
        raise NotFoundError("Issue not found.")
    return issue


def issue_detail(db: Session, issue_id: str) -> OpsIssueDetailOut:
    issue = _load_issue(db, issue_id)
    base = _issue_list_item(issue)
    manifest = issue.manifest_passenger
    passenger = manifest.passenger
    attempt = issue.call_attempt
    return OpsIssueDetailOut(
        **base.model_dump(),
        trip=_trip_ref(issue.trip),
        stop=_stop_ref(issue.stop),
        passenger=OpsPersonOut(
            id=passenger.id,
            name=passenger.name,
            phone_masked=mask_phone(passenger.phone_e164),
            seat=manifest.seat,
            language=manifest.language,
            is_live_tester=passenger.is_live_tester,
        ),
        feedback=_feedback_brief(attempt.feedback)
        if attempt and attempt.feedback
        else None,
        transcript=[
            _turn_out(turn)
            for turn in sorted(
                attempt.turns if attempt else [], key=lambda row: row.sequence
            )
        ],
        alerts=[_alert_out(alert) for alert in (attempt.alerts if attempt else [])],
        notes=[
            OpsIssueNoteOut(
                id=note.id,
                author=note.author,
                kind=note.kind,
                note=note.note,
                created_at=note.created_at,
            )
            for note in sorted(issue.notes, key=lambda row: row.created_at)
        ],
        call_status=attempt.status if attempt else None,
        provider=attempt.provider if attempt else None,
        duration_seconds=attempt.duration_seconds if attempt else None,
    )


def _add_note(
    db: Session,
    issue: Issue,
    *,
    author: str,
    kind: IssueNoteKind,
    note: str,
) -> None:
    db.add(
        IssueNote(
            id=f"inote_{uuid4().hex}",
            issue=issue,
            author=author,
            kind=kind,
            note=note,
            created_at=utcnow(),
        )
    )


def update_issue(
    db: Session, issue_id: str, payload: OpsIssueUpdate, *, actor: str = OPS_ACTOR
) -> OpsIssueUpdateResult:
    issue = _load_issue(db, issue_id)
    target_status = payload.status or issue.status
    previous_status = issue.status
    messages: list[str] = []

    new_owner = (
        payload.owner_name.strip()
        if payload.owner_name is not None
        else issue.owner_name
    )
    if payload.owner_name is not None and new_owner != issue.owner_name:
        issue.owner_name = new_owner or None
        if issue.owner_name:
            messages.append(f"Owner set to {issue.owner_name}.")
            _add_note(
                db,
                issue,
                author=actor,
                kind=IssueNoteKind.COMMENT,
                note=f"Owner assigned to {issue.owner_name}.",
            )
        else:
            messages.append("Owner cleared.")

    if target_status == IssueStatus.RESOLVED:
        if not new_owner:
            raise ConflictError("Assign an owner before resolving this issue.")
        if payload.resolution_note is not None:
            resolution_note = payload.resolution_note.strip()
        else:
            resolution_note = (issue.resolution_note or "").strip()
        if not resolution_note:
            raise ConflictError("Add an action note before resolving this issue.")
        issue.owner_name = new_owner
        issue.resolution_note = resolution_note
        issue.status = IssueStatus.RESOLVED
        issue.resolved_at = issue.resolved_at or utcnow()
        if previous_status != IssueStatus.RESOLVED:
            _add_note(
                db,
                issue,
                author=actor,
                kind=IssueNoteKind.RESOLUTION,
                note=resolution_note,
            )
            messages.append("Issue resolved.")
    else:
        if payload.resolution_note is not None and payload.resolution_note.strip():
            _add_note(
                db,
                issue,
                author=actor,
                kind=IssueNoteKind.COMMENT,
                note=payload.resolution_note.strip(),
            )
            messages.append("Action note added.")
        if target_status != previous_status:
            issue.status = target_status
            issue.resolved_at = None
            _add_note(
                db,
                issue,
                author=actor,
                kind=IssueNoteKind.STATUS_CHANGE,
                note=(
                    f"Reopened by {actor}."
                    if previous_status == IssueStatus.RESOLVED
                    else f"Status changed to {target_status.value.replace('_', ' ')} by {actor}."
                ),
            )
            messages.append(
                "Issue reopened."
                if previous_status == IssueStatus.RESOLVED
                else f"Status changed to {target_status.value.replace('_', ' ')}."
            )

    if not messages:
        messages.append("No changes saved.")
    db.commit()
    return OpsIssueUpdateResult(
        issue=issue_detail(db, issue.id),
        message=" ".join(messages),
    )


def _alert_query():
    return select(Alert).options(
        selectinload(Alert.trip),
        selectinload(Alert.stop),
        selectinload(Alert.manifest_passenger).selectinload(
            ManifestPassenger.passenger
        ),
    )


def acknowledge_alert(
    db: Session, alert_id: str, actor: str = OPS_ACTOR
) -> OpsAlertOut:
    alert = db.scalar(_alert_query().where(Alert.id == alert_id))
    if alert is None:
        raise NotFoundError("Alert not found.")
    if alert.status == AlertStatus.RESOLVED:
        raise ConflictError("Resolved alerts cannot be acknowledged.")
    if alert.status == AlertStatus.OPEN:
        alert.status = AlertStatus.ACKNOWLEDGED
        alert.acknowledged_by = actor
        alert.acknowledged_at = utcnow()
        db.commit()
    return _alert_out(alert)


def resolve_alert(db: Session, alert_id: str, actor: str = OPS_ACTOR) -> OpsAlertOut:
    alert = db.scalar(_alert_query().where(Alert.id == alert_id))
    if alert is None:
        raise NotFoundError("Alert not found.")
    if alert.status != AlertStatus.RESOLVED:
        alert.status = AlertStatus.RESOLVED
        alert.resolved_at = utcnow()
        if alert.acknowledged_at is None:
            alert.acknowledged_at = utcnow()
            alert.acknowledged_by = actor
        db.commit()
    return _alert_out(alert)


def _trip_query():
    return select(Trip).options(
        selectinload(Trip.stops),
        selectinload(Trip.manifest).selectinload(ManifestPassenger.passenger),
        selectinload(Trip.manifest).selectinload(ManifestPassenger.destination_stop),
        selectinload(Trip.call_jobs).selectinload(CallJob.stop),
        selectinload(Trip.call_jobs)
        .selectinload(CallJob.manifest_passenger)
        .selectinload(ManifestPassenger.passenger),
        selectinload(Trip.call_jobs)
        .selectinload(CallJob.attempts)
        .selectinload(CallAttempt.feedback),
        selectinload(Trip.issues).selectinload(Issue.trip),
        selectinload(Trip.issues).selectinload(Issue.stop),
        selectinload(Trip.issues)
        .selectinload(Issue.manifest_passenger)
        .selectinload(ManifestPassenger.passenger),
        selectinload(Trip.alerts).selectinload(Alert.stop),
        selectinload(Trip.alerts)
        .selectinload(Alert.manifest_passenger)
        .selectinload(ManifestPassenger.passenger),
        selectinload(Trip.alerts).selectinload(Alert.trip),
    )


def _trip_list_item(trip: Trip) -> OpsTripListItemOut:
    stops = sorted(trip.stops, key=lambda row: row.sequence)
    next_stop = _next_stop(trip)
    return OpsTripListItemOut(
        id=trip.id,
        route=trip.route_name,
        service=trip.service_name,
        bus_number=trip.bus_number,
        conductor=trip.conductor_name,
        service_date=trip.service_date,
        status=trip.status,
        stops_total=len(stops),
        stops_completed=sum(1 for stop in stops if stop.status != StopStatus.PENDING),
        next_stop_name=next_stop.name if next_stop else None,
        manifest_total=len(trip.manifest),
        live_testers=sum(1 for row in trip.manifest if row.passenger.is_live_tester),
        calls_completed=sum(
            1 for job in trip.call_jobs if job.status == CallJobStatus.COMPLETED
        ),
        calls_queued=sum(
            1 for job in trip.call_jobs if job.status in _ACTIVE_JOB_STATUSES
        ),
        calls_failed=sum(
            1 for job in trip.call_jobs if job.status in _FAILED_JOB_STATUSES
        ),
        open_issues=sum(
            1 for issue in trip.issues if issue.status != IssueStatus.RESOLVED
        ),
        open_alerts=sum(
            1 for alert in trip.alerts if alert.status != AlertStatus.RESOLVED
        ),
        urgent_alerts=sum(
            1
            for alert in trip.alerts
            if alert.severity == AlertSeverity.URGENT
            and alert.status != AlertStatus.RESOLVED
        ),
    )


def list_trips(
    db: Session,
    *,
    status=None,
    service_date: date | None = None,
    q: str | None = None,
    limit: int = 50,
) -> list[OpsTripListItemOut]:
    query = (
        _trip_query()
        .order_by(Trip.service_date.desc(), Trip.scheduled_start_at.desc())
        .limit(limit)
    )
    if status is not None:
        query = query.where(Trip.status == status)
    if service_date is not None:
        query = query.where(Trip.service_date == service_date)
    if q and (needle := q.strip()):
        like = f"%{needle}%"
        query = query.where(
            or_(
                Trip.route_name.ilike(like),
                Trip.service_name.ilike(like),
                Trip.bus_number.ilike(like),
                Trip.conductor_name.ilike(like),
            )
        )
    return [_trip_list_item(trip) for trip in db.scalars(query).all()]


def _active_allowlist(db: Session) -> set[str]:
    return set(
        db.scalars(
            select(PilotAllowlist.phone_e164).where(PilotAllowlist.active.is_(True))
        ).all()
    )


def _call_job_out(job: CallJob) -> OpsCallJobOut:
    return OpsCallJobOut(
        id=job.id,
        stop_id=job.stop_id,
        stop_name=job.stop.name,
        passenger_name=job.manifest_passenger.passenger.name,
        phone_masked=mask_phone(job.manifest_passenger.passenger.phone_e164),
        status=job.status,
        due_at=job.due_at,
        attempt_count=job.attempt_count,
        max_attempts=job.max_attempts,
        last_error=job.last_error,
        attempts=[
            OpsCallAttemptOut(
                id=attempt.id,
                attempt_number=attempt.attempt_number,
                provider=attempt.provider,
                status=attempt.status,
                started_at=attempt.started_at,
                ended_at=attempt.ended_at,
                duration_seconds=attempt.duration_seconds,
                summary=attempt.summary,
                error_message=attempt.error_message,
                has_feedback=attempt.feedback is not None,
            )
            for attempt in sorted(job.attempts, key=lambda row: row.attempt_number)
        ],
    )


def trip_detail(db: Session, trip_id: str) -> OpsTripDetailOut:
    trip = db.scalar(_trip_query().where(Trip.id == trip_id))
    if trip is None:
        raise NotFoundError("Trip not found.")
    base = _trip_list_item(trip)
    allowlist = _active_allowlist(db)

    job_counts: dict[str, dict[CallJobStatus, int]] = defaultdict(dict)
    for job in trip.call_jobs:
        job_counts[job.stop_id][job.status] = (
            job_counts[job.stop_id].get(job.status, 0) + 1
        )
    issue_counts: dict[str, int] = defaultdict(int)
    for issue in trip.issues:
        if issue.status != IssueStatus.RESOLVED:
            issue_counts[issue.stop_id] += 1
    alert_counts: dict[str, int] = defaultdict(int)
    for alert in trip.alerts:
        if alert.status != AlertStatus.RESOLVED and alert.stop_id:
            alert_counts[alert.stop_id] += 1

    destinations: dict[str, int] = defaultdict(int)
    for row in trip.manifest:
        destinations[row.destination_stop_id] += 1

    stop_views: list[OpsTripStopOut] = []
    for stop in sorted(trip.stops, key=lambda row: row.sequence):
        counts = job_counts.get(stop.id, {})
        stop_views.append(
            OpsTripStopOut(
                id=stop.id,
                sequence=stop.sequence,
                name=stop.name,
                scheduled_arrival_at=stop.scheduled_arrival_at,
                actual_arrival_at=stop.actual_arrival_at,
                departed_at=stop.departed_at,
                status=stop.status,
                passengers_destined=destinations.get(stop.id, 0),
                calls_queued=sum(
                    counts.get(status, 0) for status in _ACTIVE_JOB_STATUSES
                ),
                calls_completed=counts.get(CallJobStatus.COMPLETED, 0),
                calls_failed=sum(
                    counts.get(status, 0) for status in _FAILED_JOB_STATUSES
                ),
                issues_open=issue_counts.get(stop.id, 0),
                alerts_open=alert_counts.get(stop.id, 0),
            )
        )

    exceptions = db.scalars(
        select(StopEvent)
        .where(
            StopEvent.trip_id == trip.id,
            StopEvent.event_type == StopEventType.EXCEPTION,
        )
        .order_by(StopEvent.created_at.desc())
    ).all()
    stop_names = {stop.id: stop.name for stop in trip.stops}
    exception_views = [
        ConductorExceptionOut(
            id=event.id,
            stop_id=event.stop_id,
            stop_name=stop_names.get(event.stop_id, "Unknown stop"),
            exception_type=event.exception_type,
            note=event.note,
            created_by=event.created_by,
            created_at=event.created_at,
        )
        for event in exceptions
        if event.exception_type is not None
    ]

    return OpsTripDetailOut(
        **base.model_dump(),
        scheduled_start_at=trip.scheduled_start_at,
        actual_start_at=trip.actual_start_at,
        completed_at=trip.completed_at,
        stops=stop_views,
        manifest=[
            OpsManifestRowOut(
                manifest_passenger_id=row.id,
                passenger_id=row.passenger.id,
                name=row.passenger.name,
                seat=row.seat,
                phone_masked=mask_phone(row.passenger.phone_e164),
                language=row.language,
                is_live_tester=row.passenger.is_live_tester,
                destination_stop_id=row.destination_stop_id,
                destination_stop_name=row.destination_stop.name,
                on_allowlist=row.passenger.phone_e164 in allowlist,
            )
            for row in sorted(trip.manifest, key=lambda row: row.seat)
        ],
        calls=[
            _call_job_out(job)
            for job in sorted(trip.call_jobs, key=lambda row: (row.due_at, row.id))
        ],
        issues=[
            _issue_list_item(issue)
            for issue in sorted(
                trip.issues, key=lambda row: row.created_at, reverse=True
            )
        ],
        alerts=[
            _alert_out(alert)
            for alert in sorted(
                trip.alerts, key=lambda row: row.created_at, reverse=True
            )
        ],
        exceptions=exception_views,
        calls_paused=calls_paused(db),
        server_time=utcnow(),
    )


def ops_home(db: Session) -> OpsHomeOut:
    today = as_ist(utcnow()).date()
    trips = list_trips(db, service_date=today)
    urgent_alerts = db.scalars(
        _alert_query()
        .where(
            Alert.severity == AlertSeverity.URGENT,
            Alert.status != AlertStatus.RESOLVED,
        )
        .order_by(Alert.created_at.desc())
        .limit(10)
    ).all()

    status_rank = case(
        (Issue.severity == IssueSeverity.CRITICAL, 0),
        (Issue.severity == IssueSeverity.HIGH, 1),
        (Issue.severity == IssueSeverity.MEDIUM, 2),
        else_=3,
    )
    attention = db.scalars(
        _issue_query()
        .where(Issue.status.in_((IssueStatus.OPEN, IssueStatus.IN_REVIEW)))
        .order_by(status_rank, Issue.created_at.desc())
        .limit(10)
    ).all()

    recent_feedback = list_feedback(db, limit=6)
    pilot = pilot_status(db)
    worker = worker_health(db)

    calls_completed_today = (
        db.scalar(
            select(func.count(CallAttempt.id))
            .join(CallJob, CallAttempt.job_id == CallJob.id)
            .join(Trip, CallJob.trip_id == Trip.id)
            .where(
                Trip.service_date == today,
                CallAttempt.status == CallStatus.COMPLETED,
            )
        )
        or 0
    )
    feedback_today = (
        db.scalar(
            select(func.count(CallFeedback.id))
            .join(CallAttempt, CallFeedback.call_attempt_id == CallAttempt.id)
            .join(CallJob, CallAttempt.job_id == CallJob.id)
            .join(Trip, CallJob.trip_id == Trip.id)
            .where(Trip.service_date == today)
        )
        or 0
    )
    avg_rating_today = db.scalar(
        select(func.avg(CallFeedback.overall_rating))
        .join(CallAttempt, CallFeedback.call_attempt_id == CallAttempt.id)
        .join(CallJob, CallAttempt.job_id == CallJob.id)
        .join(Trip, CallJob.trip_id == Trip.id)
        .where(Trip.service_date == today)
    )
    open_urgent_alerts = (
        db.scalar(
            select(func.count(Alert.id)).where(
                Alert.severity == AlertSeverity.URGENT,
                Alert.status != AlertStatus.RESOLVED,
            )
        )
        or 0
    )
    open_issues = (
        db.scalar(
            select(func.count(Issue.id)).where(
                Issue.status.in_((IssueStatus.OPEN, IssueStatus.IN_REVIEW))
            )
        )
        or 0
    )

    return OpsHomeOut(
        server_time=utcnow(),
        calls_paused=pilot.calls_paused,
        pilot_reason=pilot.reason,
        worker=worker,
        allowlist_entries=pilot.allowlist_entries,
        live_testers=pilot.live_testers,
        urgent_alerts=[_alert_out(alert) for alert in urgent_alerts],
        attention_issues=[_issue_list_item(issue) for issue in attention],
        today_trips=trips,
        recent_feedback=recent_feedback,
        stats=OpsHomeStatsOut(
            open_urgent_alerts=int(open_urgent_alerts),
            open_issues=int(open_issues),
            calls_completed_today=int(calls_completed_today),
            feedback_today=int(feedback_today),
            avg_rating_today=(
                round(float(avg_rating_today), 1)
                if avg_rating_today is not None
                else None
            ),
            trips_today=len(trips),
        ),
    )
