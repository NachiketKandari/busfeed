from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..domain.agent_schemas import (
    AgentContextOut,
    AgentContextStop,
    AgentToolResult,
    PilotFeedbackRequest,
    SafetyFlagRequest,
    StopMismatchRequest,
)
from ..domain.enums import (
    AlertSeverity,
    AlertSource,
    AlertType,
    FeedbackSource,
    IssueCategory,
    IssueSeverity,
)
from ..domain.errors import NotFoundError
from ..domain.models import CallAttempt, CallJob, ManifestPassenger, Trip
from ..domain.policy import LATE_NIGHT_END_HOUR, LATE_NIGHT_START_HOUR
from ..timeutils import as_ist, utcnow
from .call_controls import calls_paused
from .pilot_events import (
    COMPANY_NAME,
    default_severity,
    ensure_feedback,
    first_name,
    log_tool,
    match_stop,
    upsert_alert,
    upsert_issue,
)


def _load_attempt(db: Session, call_attempt_id: str) -> CallAttempt:
    attempt = db.scalar(
        select(CallAttempt)
        .where(CallAttempt.id == call_attempt_id)
        .options(
            selectinload(CallAttempt.job)
            .selectinload(CallJob.trip)
            .selectinload(Trip.stops),
            selectinload(CallAttempt.job).selectinload(CallJob.stop),
            selectinload(CallAttempt.job)
            .selectinload(CallJob.manifest_passenger)
            .selectinload(ManifestPassenger.passenger),
            selectinload(CallAttempt.feedback),
            selectinload(CallAttempt.issue),
        )
    )
    if attempt is None:
        raise NotFoundError("Call attempt not found.")
    return attempt


def trip_context(db: Session, call_attempt_id: str) -> AgentContextOut:
    attempt = _load_attempt(db, call_attempt_id)
    job = attempt.job
    trip = job.trip
    manifest = job.manifest_passenger
    passenger = manifest.passenger
    now_ist = as_ist(utcnow())
    late_night = (
        now_ist.hour >= LATE_NIGHT_START_HOUR or now_ist.hour < LATE_NIGHT_END_HOUR
    )
    stops = [
        AgentContextStop(id=stop.id, name=stop.name, sequence=stop.sequence)
        for stop in sorted(trip.stops, key=lambda row: row.sequence)
    ]
    context = AgentContextOut(
        call_attempt_id=attempt.id,
        job_id=job.id,
        trip_id=trip.id,
        route=trip.route_name,
        service_name=trip.service_name,
        bus_number=trip.bus_number,
        conductor_name=trip.conductor_name,
        company_name=COMPANY_NAME,
        stop=AgentContextStop(
            id=job.stop.id,
            name=job.stop.name,
            sequence=job.stop.sequence,
        ),
        passenger_first_name=first_name(passenger.name),
        seat=manifest.seat,
        language=manifest.language,
        attempt_number=attempt.attempt_number,
        is_test=attempt.is_test,
        late_night=late_night,
        ask_safety=late_night,
        calls_paused=calls_paused(db),
        has_feedback=attempt.feedback is not None,
        has_issue=attempt.issue is not None,
        stops=stops,
    )
    log_tool(
        db,
        attempt,
        "trip_context",
        {"call_attempt_id": attempt.id},
        {
            "trip_id": trip.id,
            "stop": job.stop.name,
            "language": manifest.language.value,
            "late_night": late_night,
        },
    )
    db.commit()
    return context


def record_feedback(db: Session, payload: PilotFeedbackRequest) -> AgentToolResult:
    attempt = _load_attempt(db, payload.call_attempt_id)
    feedback = ensure_feedback(db, attempt, source=FeedbackSource.AGENT)
    feedback.source = FeedbackSource.AGENT
    data = payload.model_dump(exclude_unset=True)
    for field in (
        "overall_rating",
        "feedback_note",
        "stop_confirmed",
        "reported_stop_name",
        "reached_safely",
        "safety_detail",
        "callback_requested",
    ):
        if field in data:
            setattr(feedback, field, data[field])

    if "reported_stop_name" in data:
        reported = match_stop(attempt, name=payload.reported_stop_name)
        feedback.reported_stop_id = reported.id if reported else None

    issue = attempt.issue
    if payload.issue_category is not None:
        description = (
            payload.issue_description
            or payload.feedback_note
            or "Issue reported during the feedback call."
        )
        issue = upsert_issue(
            db,
            attempt,
            category=payload.issue_category,
            severity=payload.issue_severity or default_severity(payload.issue_category),
            description=description,
            author="BusFeed agent",
        )

    log_tool(
        db,
        attempt,
        "record_feedback",
        payload.model_dump(exclude_none=True),
        {
            "saved": True,
            "feedback_id": feedback.id,
            "issue_id": issue.id if issue else None,
        },
    )
    db.commit()
    return AgentToolResult(
        call_attempt_id=attempt.id,
        feedback_id=feedback.id,
        issue_id=issue.id if issue else None,
    )


def flag_stop_mismatch(db: Session, payload: StopMismatchRequest) -> AgentToolResult:
    attempt = _load_attempt(db, payload.call_attempt_id)
    feedback = ensure_feedback(db, attempt, source=FeedbackSource.AGENT)
    feedback.source = FeedbackSource.AGENT
    feedback.stop_confirmed = False

    reported = match_stop(
        attempt,
        name=payload.reported_stop_name,
        stop_id=payload.reported_stop_id,
    )
    feedback.reported_stop_id = reported.id if reported else None
    feedback.reported_stop_name = payload.reported_stop_name or (
        reported.name if reported else None
    )

    passenger_name = first_name(attempt.job.manifest_passenger.passenger.name)
    actual_stop = attempt.job.stop.name
    reported_label = (
        payload.reported_stop_name
        or (reported.name if reported else None)
        or "another stop"
    )
    onboard = payload.still_onboard is True
    message = (
        f"{passenger_name} reported getting off at {reported_label}, "
        f"but the conductor marked arrival at {actual_stop}."
    )
    if onboard:
        message += " The passenger is still on the bus."
    elif payload.still_onboard is False:
        message += " The passenger confirmed they are safe."
    if payload.detail:
        message += f" {payload.detail}"

    issue = upsert_issue(
        db,
        attempt,
        category=IssueCategory.STOP_BOARDING,
        severity=IssueSeverity.CRITICAL if onboard else IssueSeverity.HIGH,
        description=payload.detail or message,
        author="BusFeed agent",
    )
    alert = upsert_alert(
        db,
        attempt,
        suffix="mismatch",
        alert_type=AlertType.STOP_MISMATCH,
        severity=AlertSeverity.URGENT if onboard else AlertSeverity.WARNING,
        message=message,
        still_onboard=payload.still_onboard,
        reported_stop_name=payload.reported_stop_name
        or (reported.name if reported else None),
        source=AlertSource.AGENT,
    )
    log_tool(
        db,
        attempt,
        "flag_stop_mismatch",
        payload.model_dump(exclude_none=True),
        {
            "saved": True,
            "alert_id": alert.id,
            "issue_id": issue.id,
            "urgent": onboard,
        },
    )
    db.commit()
    return AgentToolResult(
        call_attempt_id=attempt.id,
        feedback_id=feedback.id,
        issue_id=issue.id,
        alert_id=alert.id,
    )


def flag_safety(db: Session, payload: SafetyFlagRequest) -> AgentToolResult:
    attempt = _load_attempt(db, payload.call_attempt_id)
    feedback = ensure_feedback(db, attempt, source=FeedbackSource.AGENT)
    feedback.source = FeedbackSource.AGENT
    feedback.reached_safely = False
    feedback.safety_detail = payload.detail

    passenger_name = first_name(attempt.job.manifest_passenger.passenger.name)
    stop_name = attempt.job.stop.name
    message = (
        f"{passenger_name} reported a safety concern after {stop_name}: "
        f"{payload.detail}"
    )
    if payload.still_onboard is True:
        message += " The passenger is still on the bus."

    issue = upsert_issue(
        db,
        attempt,
        category=IssueCategory.SAFETY,
        severity=IssueSeverity.CRITICAL,
        description=payload.detail,
        author="BusFeed agent",
    )
    alert = upsert_alert(
        db,
        attempt,
        suffix="safety",
        alert_type=AlertType.SAFETY,
        severity=AlertSeverity.URGENT,
        message=message,
        still_onboard=payload.still_onboard,
        source=AlertSource.AGENT,
    )
    log_tool(
        db,
        attempt,
        "flag_safety",
        payload.model_dump(exclude_none=True),
        {"saved": True, "alert_id": alert.id, "issue_id": issue.id},
    )
    db.commit()
    return AgentToolResult(
        call_attempt_id=attempt.id,
        feedback_id=feedback.id,
        issue_id=issue.id,
        alert_id=alert.id,
    )
