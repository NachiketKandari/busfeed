from __future__ import annotations

import re
from typing import Any
from uuid import uuid4

from sqlalchemy.orm import Session

from ..domain.enums import (
    AlertSeverity,
    AlertSource,
    AlertStatus,
    AlertType,
    EventSource,
    FeedbackSource,
    IssueCategory,
    IssueNoteKind,
    IssueSeverity,
    IssueStatus,
)
from ..domain.models import (
    Alert,
    CallAttempt,
    CallFeedback,
    Issue,
    IssueNote,
    ToolEvent,
    TripStop,
)
from ..timeutils import utcnow
from .extraction import bool_value, nested_value, rating, text

COMPANY_NAME = "Sahyadri Roadways"

_CATEGORY_PRIORITY = {
    IssueCategory.SAFETY: 5,
    IssueCategory.STOP_BOARDING: 4,
    IssueCategory.PUNCTUALITY: 3,
    IssueCategory.STAFF: 3,
    IssueCategory.CLEANLINESS: 2,
    IssueCategory.BUS_CONDITION: 2,
    IssueCategory.OTHER: 1,
}
_SEVERITY_PRIORITY = {
    IssueSeverity.LOW: 1,
    IssueSeverity.MEDIUM: 2,
    IssueSeverity.HIGH: 3,
    IssueSeverity.CRITICAL: 4,
}
_ALERT_SEVERITY_PRIORITY = {
    AlertSeverity.WARNING: 1,
    AlertSeverity.URGENT: 2,
}
_CATEGORY_ALIASES = {
    "safety": IssueCategory.SAFETY,
    "punctuality": IssueCategory.PUNCTUALITY,
    "delay": IssueCategory.PUNCTUALITY,
    "cleanliness": IssueCategory.CLEANLINESS,
    "clean": IssueCategory.CLEANLINESS,
    "staff": IssueCategory.STAFF,
    "conductor": IssueCategory.STAFF,
    "driver": IssueCategory.STAFF,
    "stop_boarding": IssueCategory.STOP_BOARDING,
    "stop-boarding": IssueCategory.STOP_BOARDING,
    "stop boarding": IssueCategory.STOP_BOARDING,
    "stops": IssueCategory.STOP_BOARDING,
    "stop": IssueCategory.STOP_BOARDING,
    "boarding": IssueCategory.STOP_BOARDING,
    "bus_condition": IssueCategory.BUS_CONDITION,
    "bus-condition": IssueCategory.BUS_CONDITION,
    "bus condition": IssueCategory.BUS_CONDITION,
    "other": IssueCategory.OTHER,
}
_SEVERITY_ALIASES = {
    "low": IssueSeverity.LOW,
    "medium": IssueSeverity.MEDIUM,
    "high": IssueSeverity.HIGH,
    "critical": IssueSeverity.CRITICAL,
}


def first_name(name: str) -> str:
    return name.split()[0] if name.strip() else "there"


def match_stop(
    attempt: CallAttempt,
    *,
    name: str | None = None,
    stop_id: str | None = None,
) -> TripStop | None:
    stops = attempt.job.trip.stops
    if stop_id:
        return next((stop for stop in stops if stop.id == stop_id), None)
    if name:
        lowered = name.strip().lower()
        return next((stop for stop in stops if stop.name.lower() == lowered), None)
    return None


def default_severity(category: IssueCategory) -> IssueSeverity:
    return {
        IssueCategory.SAFETY: IssueSeverity.CRITICAL,
        IssueCategory.STOP_BOARDING: IssueSeverity.HIGH,
        IssueCategory.PUNCTUALITY: IssueSeverity.MEDIUM,
        IssueCategory.STAFF: IssueSeverity.MEDIUM,
    }.get(category, IssueSeverity.LOW)


def parse_category(value: Any) -> IssueCategory | None:
    if isinstance(value, IssueCategory):
        return value
    if value is None:
        return None
    lowered = str(value).strip().lower()
    if not lowered or lowered in {"none", "null", "n/a", "na"}:
        return None
    return _CATEGORY_ALIASES.get(lowered)


def parse_severity(value: Any) -> IssueSeverity | None:
    if isinstance(value, IssueSeverity):
        return value
    if value is None:
        return None
    lowered = str(value).strip().lower()
    if not lowered or lowered in {"none", "null", "n/a", "na"}:
        return None
    return _SEVERITY_ALIASES.get(lowered)


def ensure_feedback(
    db: Session,
    attempt: CallAttempt,
    *,
    source: FeedbackSource = FeedbackSource.AGENT,
) -> CallFeedback:
    if attempt.feedback is None:
        feedback = CallFeedback(
            id=f"fb_{attempt.id}",
            call_attempt_id=attempt.id,
            source=source,
        )
        db.add(feedback)
        attempt.feedback = feedback
    return attempt.feedback


def upsert_issue(
    db: Session,
    attempt: CallAttempt,
    *,
    category: IssueCategory,
    severity: IssueSeverity,
    description: str,
    author: str = "BusFeed agent",
) -> Issue:
    issue = attempt.issue
    if issue is None:
        issue = Issue(
            id=f"iss_{attempt.id}",
            call_attempt_id=attempt.id,
            trip_id=attempt.job.trip_id,
            stop_id=attempt.job.stop_id,
            manifest_passenger_id=attempt.job.manifest_passenger_id,
            category=category,
            severity=severity,
            description=description[:2000],
            status=IssueStatus.OPEN,
        )
        db.add(issue)
        db.add(
            IssueNote(
                id=f"inote_{uuid4().hex}",
                issue=issue,
                author=author,
                kind=IssueNoteKind.COMMENT,
                note="Raised automatically from the passenger call.",
                created_at=utcnow(),
            )
        )
        attempt.issue = issue
        return issue

    if _CATEGORY_PRIORITY[category] >= _CATEGORY_PRIORITY[issue.category]:
        issue.category = category
    if _SEVERITY_PRIORITY[severity] > _SEVERITY_PRIORITY[issue.severity]:
        issue.severity = severity
    if description and not issue.description:
        issue.description = description[:2000]
    return issue


def upsert_alert(
    db: Session,
    attempt: CallAttempt,
    *,
    suffix: str,
    alert_type: AlertType,
    severity: AlertSeverity,
    message: str,
    still_onboard: bool | None,
    reported_stop_name: str | None = None,
    source: AlertSource = AlertSource.AGENT,
) -> Alert:
    alert_id = f"alt_{attempt.id}_{suffix}"
    alert = db.get(Alert, alert_id)
    if alert is None:
        alert = Alert(
            id=alert_id,
            trip_id=attempt.job.trip_id,
            stop_id=attempt.job.stop_id,
            manifest_passenger_id=attempt.job.manifest_passenger_id,
            call_attempt_id=attempt.id,
            source=source,
            type=alert_type,
            severity=severity,
            status=AlertStatus.OPEN,
            message=message[:2000],
            marked_stop_id=attempt.job.stop_id,
            reported_stop_name=reported_stop_name,
            still_onboard=still_onboard,
            created_at=utcnow(),
        )
        db.add(alert)
        return alert

    # A repeated write updates the evidence but never reopens a resolved alert
    # or downgrades an urgent one.
    alert.message = message[:2000]
    alert.still_onboard = still_onboard
    alert.reported_stop_name = reported_stop_name
    alert.marked_stop_id = attempt.job.stop_id
    if _ALERT_SEVERITY_PRIORITY[severity] > _ALERT_SEVERITY_PRIORITY[alert.severity]:
        alert.severity = severity
    return alert


def log_tool(
    db: Session,
    attempt: CallAttempt,
    tool: str,
    request: dict[str, Any],
    response: dict[str, Any],
    *,
    source: EventSource = EventSource.AGENT,
    error: str | None = None,
) -> ToolEvent:
    event = ToolEvent(
        id=f"tev_{uuid4().hex}",
        call_attempt_id=attempt.id,
        tool=tool,
        request=request,
        response=response,
        latency_ms=0,
        source=source,
        error=error,
        created_at=utcnow(),
    )
    db.add(event)
    return event


def apply_post_call_extraction(
    db: Session,
    attempt: CallAttempt,
    data: Any,
) -> dict[str, Any]:
    """Populate feedback/issue/alert from explicit post-call fields.

    This is the safety net after the webhook. It only uses explicit structured
    values (Bolna `extracted_data` or the agent's tool payload); it never turns
    free text into an urgent alert.
    """
    if not isinstance(data, dict):
        return {"applied": False}

    overall = rating(nested_value(data, {"overall_rating", "overall", "rating"}))
    note = text(nested_value(data, {"feedback_note", "note", "suggestion", "comment"}))
    stop_confirmed = bool_value(
        nested_value(data, {"stop_confirmed", "stop_confirmation"})
    )
    reported_name = text(
        nested_value(data, {"reported_stop_name", "reported_stop"}),
        limit=120,
    )
    reached_safely = bool_value(nested_value(data, {"reached_safely", "safe_arrival"}))
    safety_detail = text(nested_value(data, {"safety_detail", "safety_note"}))
    callback_requested = (
        bool_value(nested_value(data, {"callback_requested", "callback"})) or False
    )
    still_onboard = bool_value(nested_value(data, {"still_onboard", "still_on_bus"}))
    issue_category = parse_category(nested_value(data, {"issue_category", "category"}))
    issue_description = text(
        nested_value(data, {"issue_description", "issue_note", "description"})
    )
    issue_severity = parse_severity(nested_value(data, {"issue_severity", "severity"}))

    if (
        overall is None
        and note is None
        and stop_confirmed is None
        and reported_name is None
        and reached_safely is None
        and safety_detail is None
        and still_onboard is None
        and issue_category is None
        and not callback_requested
    ):
        return {"applied": False}

    feedback = attempt.feedback
    feedback_signal = (
        any(
            value is not None
            for value in (
                overall,
                note,
                stop_confirmed,
                reported_name,
                reached_safely,
                safety_detail,
            )
        )
        or callback_requested
    )
    if feedback_signal:
        feedback = ensure_feedback(db, attempt, source=FeedbackSource.FALLBACK)
        if feedback.overall_rating is None and overall is not None:
            feedback.overall_rating = overall
        if feedback.feedback_note is None and note is not None:
            feedback.feedback_note = note
        if feedback.stop_confirmed is None and stop_confirmed is not None:
            feedback.stop_confirmed = stop_confirmed
        if feedback.reported_stop_name is None and reported_name is not None:
            feedback.reported_stop_name = reported_name
            matched = match_stop(attempt, name=reported_name)
            feedback.reported_stop_id = matched.id if matched else None
        if feedback.reached_safely is None and reached_safely is not None:
            feedback.reached_safely = reached_safely
        if feedback.safety_detail is None and safety_detail is not None:
            feedback.safety_detail = safety_detail
        if callback_requested:
            feedback.callback_requested = True

    actual_stop = attempt.job.stop.name
    reported_mismatch = (
        reported_name is not None
        and reported_name.strip().lower() != actual_stop.lower()
    )
    mismatch = (
        stop_confirmed is False
        or still_onboard is True
        or reported_mismatch
        or issue_category is IssueCategory.STOP_BOARDING
    )
    safety = reached_safely is False or issue_category is IssueCategory.SAFETY

    issue = None
    if safety:
        detail = (
            safety_detail
            or issue_description
            or note
            or "Safety concern reported after the call."
        )
        issue = upsert_issue(
            db,
            attempt,
            category=IssueCategory.SAFETY,
            severity=IssueSeverity.CRITICAL,
            description=detail,
            author="BusFeed post-call",
        )
    elif mismatch:
        detail = (
            issue_description
            or note
            or f"Passenger reported a stop mismatch at {actual_stop}."
        )
        issue = upsert_issue(
            db,
            attempt,
            category=IssueCategory.STOP_BOARDING,
            severity=IssueSeverity.CRITICAL
            if still_onboard is True
            else IssueSeverity.HIGH,
            description=detail,
            author="BusFeed post-call",
        )
    elif issue_category is not None:
        detail = issue_description or note or "Issue reported after the call."
        issue = upsert_issue(
            db,
            attempt,
            category=issue_category,
            severity=issue_severity or default_severity(issue_category),
            description=detail,
            author="BusFeed post-call",
        )

    alert_ids: list[str] = []
    if mismatch:
        passenger = first_name(attempt.job.manifest_passenger.passenger.name)
        reported_label = reported_name or "another stop"
        message = (
            f"{passenger} reported getting off at {reported_label}, "
            f"but the conductor marked arrival at {actual_stop}."
        )
        if still_onboard is True:
            message += " The passenger is still on the bus."
        elif still_onboard is False:
            message += " The passenger confirmed they are safe."
        alert = upsert_alert(
            db,
            attempt,
            suffix="mismatch",
            alert_type=AlertType.STOP_MISMATCH,
            severity=AlertSeverity.URGENT
            if still_onboard is True
            else AlertSeverity.WARNING,
            message=message,
            still_onboard=still_onboard,
            reported_stop_name=reported_name,
            source=AlertSource.SYSTEM,
        )
        alert_ids.append(alert.id)

    if safety:
        passenger = first_name(attempt.job.manifest_passenger.passenger.name)
        detail = safety_detail or issue_description or note or "Safety concern."
        message = f"{passenger} reported a safety concern after {actual_stop}: {detail}"
        if still_onboard is True:
            message += " The passenger is still on the bus."
        alert = upsert_alert(
            db,
            attempt,
            suffix="safety",
            alert_type=AlertType.SAFETY,
            severity=AlertSeverity.URGENT,
            message=message,
            still_onboard=still_onboard,
            reported_stop_name=reported_name,
            source=AlertSource.SYSTEM,
        )
        alert_ids.append(alert.id)

    response = {
        "applied": True,
        "source": "extracted_data",
        "feedback_id": feedback.id if feedback else None,
        "issue_id": issue.id if issue else None,
        "alert_ids": alert_ids,
        "mismatch": mismatch,
        "safety": safety,
    }
    log_tool(
        db,
        attempt,
        "post_call_extraction",
        {"source": "extracted_data"},
        response,
        source=EventSource.WEBHOOK,
    )
    return response


def extract_rating_from_text(texts: list[str | None]) -> int | None:
    patterns = (
        r"(?<!\d)([1-5])\s*(?:out of|/)\s*5",
        r"(?:rated|rating|score)[^0-9]{0,24}([1-5])",
        r"([1-5])\s*(?:stars?|star)\b",
        r"([1-5])\s*(?:में से|मे से|पैकी)\s*5",
        r"5\s*(?:में से|मे से|पैकी)\s*([1-5])",
    )
    for text_value in texts:
        if not text_value:
            continue
        for pattern in patterns:
            match = re.search(pattern, text_value, re.IGNORECASE)
            if match:
                value = int(match.group(1))
                if 1 <= value <= 5:
                    return value
    return None


def apply_post_call_transcript_fallback(
    db: Session,
    attempt: CallAttempt,
    *,
    summary: str | None,
    transcript: str | None,
) -> dict[str, Any]:
    """Recover only a rating and summary when structured data is missing.

    This is deliberately conservative: it never infers an issue or an alert
    from free text. Ratings are read from explicit "N out of 5" style phrases.
    """
    if attempt.feedback is not None and attempt.feedback.overall_rating is not None:
        return {"applied": False}

    rating_value = extract_rating_from_text([summary, transcript])
    if rating_value is None:
        return {"applied": False}

    feedback = ensure_feedback(db, attempt, source=FeedbackSource.FALLBACK)
    if feedback.overall_rating is None:
        feedback.overall_rating = rating_value
    if feedback.feedback_note is None and summary:
        feedback.feedback_note = summary[:2000]

    response = {
        "applied": True,
        "source": "transcript_fallback",
        "feedback_id": feedback.id,
        "rating": rating_value,
    }
    log_tool(
        db,
        attempt,
        "post_call_fallback",
        {"source": "summary_transcript"},
        response,
        source=EventSource.WEBHOOK,
    )
    return response
