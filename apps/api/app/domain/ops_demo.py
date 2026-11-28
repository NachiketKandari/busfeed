from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Passenger
from ..timeutils import as_ist, utcnow
from .enums import (
    AlertSeverity,
    AlertSource,
    AlertStatus,
    AlertType,
    CallJobStatus,
    CallStatus,
    EventSource,
    FeedbackSource,
    IssueCategory,
    IssueNoteKind,
    IssueSeverity,
    IssueStatus,
    Language,
    StopStatus,
    TripStatus,
)
from .models import (
    Alert,
    CallAttempt,
    CallAttemptTurn,
    CallFeedback,
    CallJob,
    Issue,
    IssueNote,
    ManifestPassenger,
    ToolEvent,
    Trip,
    TripStop,
)
from .seed import (
    BUS_NUMBER,
    CONDUCTOR_NAME,
    PASSENGERS,
    ROUTE_CODE,
    ROUTE_NAME,
    SERVICE_NAME,
    STOPS,
    TRIP_ID,
)

DEMO_TRIP_ID = "trp_demo_history_001"


@dataclass(frozen=True)
class OpsDemoReport:
    created: bool
    trip_id: str
    calls: int
    feedback: int
    issues: int
    alerts: int
    message: str

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class DemoCallSpec:
    key: str
    rating: int
    note: str
    stop_confirmed: bool
    callback_requested: bool
    issue_category: IssueCategory | None = None
    issue_severity: IssueSeverity | None = None
    issue_status: IssueStatus | None = None
    issue_owner: str | None = None
    issue_note: str | None = None
    resolved_note: str | None = None
    alert_type: AlertType | None = None
    alert_severity: AlertSeverity | None = None
    alert_status: AlertStatus | None = None
    alert_message: str | None = None
    acknowledged_by: str | None = None
    still_onboard: bool | None = None
    reported_stop_name: str | None = None
    reached_safely: bool | None = None
    safety_detail: str | None = None
    late_night: bool = False


CALL_SPECS: tuple[DemoCallSpec, ...] = (
    DemoCallSpec(
        key="demo_001",
        rating=5,
        note="Clean bus, polite conductor, reached Hinjewadi on time.",
        stop_confirmed=True,
        callback_requested=False,
    ),
    DemoCallSpec(
        key="demo_002",
        rating=2,
        note="Bus was 25 minutes late at Talegaon and there was no update.",
        stop_confirmed=True,
        callback_requested=True,
        issue_category=IssueCategory.PUNCTUALITY,
        issue_severity=IssueSeverity.HIGH,
        issue_status=IssueStatus.OPEN,
        alert_type=AlertType.OPERATIONAL,
        alert_severity=AlertSeverity.WARNING,
        alert_status=AlertStatus.ACKNOWLEDGED,
        alert_message="Rohan Mehta reported a 25-minute delay at Talegaon.",
        acknowledged_by="Ops Lead",
    ),
    DemoCallSpec(
        key="demo_003",
        rating=3,
        note="Seat and floor were dirty, and the AC vent above 3A was broken.",
        stop_confirmed=True,
        callback_requested=False,
        issue_category=IssueCategory.CLEANLINESS,
        issue_severity=IssueSeverity.MEDIUM,
        issue_status=IssueStatus.IN_REVIEW,
        issue_owner="Ops Lead",
        issue_note="Cleaning crew asked to check the rear bay before the return trip.",
    ),
    DemoCallSpec(
        key="demo_004",
        rating=1,
        note="Khandala was skipped. I had to stay on the bus and got off at Vashi.",
        stop_confirmed=False,
        callback_requested=True,
        issue_category=IssueCategory.STOP_BOARDING,
        issue_severity=IssueSeverity.CRITICAL,
        issue_status=IssueStatus.OPEN,
        alert_type=AlertType.STOP_MISMATCH,
        alert_severity=AlertSeverity.URGENT,
        alert_status=AlertStatus.OPEN,
        alert_message=("Meera Joshi was still on the bus after Khandala was skipped."),
        still_onboard=True,
        reported_stop_name="Khandala",
    ),
    DemoCallSpec(
        key="demo_005",
        rating=2,
        note="The driver braked hard near Vashi and a passenger fell in the aisle.",
        stop_confirmed=True,
        callback_requested=True,
        issue_category=IssueCategory.SAFETY,
        issue_severity=IssueSeverity.CRITICAL,
        issue_status=IssueStatus.IN_REVIEW,
        issue_owner="Ops Lead",
        issue_note="Driver and conductor asked for a written incident note.",
        alert_type=AlertType.SAFETY,
        alert_severity=AlertSeverity.URGENT,
        alert_status=AlertStatus.OPEN,
        alert_message="Aditya Patil reported hard braking and a fall near Vashi.",
        reached_safely=False,
        safety_detail="A passenger fell in the aisle after sudden braking.",
    ),
    DemoCallSpec(
        key="demo_006",
        rating=4,
        note="Dadar was called clearly, but the conductor could have announced it earlier.",
        stop_confirmed=True,
        callback_requested=False,
        issue_category=IssueCategory.STAFF,
        issue_severity=IssueSeverity.LOW,
        issue_status=IssueStatus.RESOLVED,
        issue_owner="Ops Lead",
        resolved_note=(
            "Conductor coached on early stop announcements; follow-up completed."
        ),
    ),
)


def _first_name(name: str) -> str:
    return name.split()[0]


def _turns(
    spec: DemoCallSpec,
    *,
    language: Language,
    name: str,
    stop_name: str,
) -> list[tuple[str, str]]:
    first = _first_name(name)
    if language == Language.EN:
        turns = [
            (
                "agent",
                f"Hi {first}, this is BusFeed calling after your trip to {stop_name}. Is now a good time?",
            ),
            ("passenger", "Yes, go ahead."),
            ("agent", "How would you rate the journey overall, out of five?"),
            ("passenger", f"{spec.rating} out of 5. {spec.note}"),
            ("agent", "Thank you. I have noted that for the operations team."),
            ("passenger", "Okay, thank you."),
        ]
        safety = (
            "It's late. Have you reached home safely?",
            "Yes, I'm home now."
            if spec.reached_safely is not False
            else "No, I don't feel safe yet.",
        )
    elif language == Language.MR:
        turns = [
            (
                "agent",
                f"Namaskar {first}, BusFeed madhun bolat aahot. {stop_name} nantarcha pravass kasa hota?",
            ),
            ("passenger", "Ho, sanga."),
            ("agent", "Overall journey la 5 paiki kiti rating dyal?"),
            ("passenger", f"{spec.rating} paiki 5. {spec.note}"),
            ("agent", "Theek aahe, mi ha feedback ops team la sangto."),
            ("passenger", "Dhanyavaad."),
        ]
        safety = (
            "Ushira zala. Tumhi ghari surakshit pahunchlat ka?",
            "Ho, mi ghari aahot."
            if spec.reached_safely is not False
            else "Nahi, mi ajun surakshit nahi.",
        )
    else:
        turns = [
            (
                "agent",
                f"Namaste {first}, BusFeed se baat kar rahi hoon. {stop_name} ke baad aapka safar kaisa raha?",
            ),
            ("passenger", "Haan, boliye."),
            ("agent", "Overall journey ko paanch mein se kitna rating denge?"),
            ("passenger", f"{spec.rating} out of 5. {spec.note}"),
            ("agent", "Theek hai, main yeh feedback ops team ko de rahi hoon."),
            ("passenger", "Dhanyavaad."),
        ]
        safety = (
            "Raat ho gayi hai. Aap safely ghar pahunch gaye?",
            "Haan, main ghar pahunch gaya."
            if spec.reached_safely is not False
            else "Nahi, main abhi safe nahi hoon.",
        )
    if spec.late_night:
        turns.insert(-2, ("agent", safety[0]))
        turns.insert(-1, ("passenger", safety[1]))
    return turns


def _seed_tool_events(
    db: Session,
    attempt: CallAttempt,
    spec: DemoCallSpec,
    *,
    prefix: str,
    trip: Trip,
    stop: TripStop,
    language: Language,
) -> None:
    """Mirror the clean pilot tool contract in the local demo data."""
    created = attempt.started_at or utcnow()
    db.add(
        ToolEvent(
            id=f"tev_{prefix}_01_context",
            call_attempt_id=attempt.id,
            tool="trip_context",
            request={"call_attempt_id": attempt.id},
            response={
                "trip_id": trip.id,
                "stop": stop.name,
                "language": language.value,
                "late_night": spec.late_night,
            },
            latency_ms=0,
            source=EventSource.AGENT,
            created_at=created + timedelta(seconds=2),
        )
    )
    feedback_request = {
        "call_attempt_id": attempt.id,
        "overall_rating": spec.rating,
        "feedback_note": spec.note,
        "stop_confirmed": spec.stop_confirmed,
        "callback_requested": spec.callback_requested,
    }
    if spec.issue_category is not None:
        feedback_request["issue_category"] = spec.issue_category.value
        feedback_request["issue_description"] = spec.note
    if spec.reported_stop_name:
        feedback_request["reported_stop_name"] = spec.reported_stop_name
    if spec.reached_safely is not None:
        feedback_request["reached_safely"] = spec.reached_safely
    db.add(
        ToolEvent(
            id=f"tev_{prefix}_03_feedback",
            call_attempt_id=attempt.id,
            tool="record_feedback",
            request=feedback_request,
            response={
                "saved": True,
                "feedback_id": f"fb_demo_hist_{attempt.id.rsplit('_', 1)[-1]}",
                "issue_id": (
                    f"iss_demo_hist_{attempt.id.rsplit('_', 1)[-1]}"
                    if spec.issue_category is not None
                    else None
                ),
            },
            latency_ms=0,
            source=EventSource.AGENT,
            created_at=created + timedelta(seconds=70),
        )
    )
    if spec.alert_type == AlertType.STOP_MISMATCH:
        db.add(
            ToolEvent(
                id=f"tev_{prefix}_02_mismatch",
                call_attempt_id=attempt.id,
                tool="flag_stop_mismatch",
                request={
                    "call_attempt_id": attempt.id,
                    "reported_stop_name": spec.reported_stop_name,
                    "still_onboard": spec.still_onboard,
                },
                response={"saved": True, "urgent": spec.still_onboard is True},
                latency_ms=0,
                source=EventSource.AGENT,
                created_at=created + timedelta(seconds=45),
            )
        )
    if spec.alert_type == AlertType.SAFETY:
        db.add(
            ToolEvent(
                id=f"tev_{prefix}_02_safety",
                call_attempt_id=attempt.id,
                tool="flag_safety",
                request={
                    "call_attempt_id": attempt.id,
                    "detail": spec.safety_detail or spec.note,
                    "still_onboard": spec.still_onboard,
                },
                response={"saved": True, "urgent": True},
                latency_ms=0,
                source=EventSource.AGENT,
                created_at=created + timedelta(seconds=45),
            )
        )


def _seed_retry_jobs(
    db: Session,
    trip: Trip,
    manifest: dict[str, ManifestPassenger],
    stops: list[TripStop],
    trip_start: datetime,
) -> None:
    """Add one exhausted retry and one failed dial to the demo trip."""
    destination = stops[8]
    no_answer_manifest = manifest["demo_007"]
    no_answer_passenger = no_answer_manifest.passenger
    no_answer = CallJob(
        id="job_demo_hist_07",
        trip=trip,
        stop=destination,
        manifest_passenger=no_answer_manifest,
        status=CallJobStatus.NO_ANSWER,
        due_at=trip_start + timedelta(hours=3, minutes=52),
        attempt_count=2,
        max_attempts=2,
        last_error="No answer after the final attempt.",
    )
    db.add(no_answer)
    for number, started in enumerate(
        (
            trip_start + timedelta(hours=4),
            trip_start + timedelta(hours=4, minutes=10),
        ),
        start=1,
    ):
        db.add(
            CallAttempt(
                id=f"att_demo_hist_07_{number:02d}",
                job=no_answer,
                attempt_number=number,
                provider="demo",
                provider_call_id=f"demo_call_hist_07_{number:02d}",
                status=CallStatus.NO_ANSWER,
                language=no_answer_manifest.language,
                recipient_phone=no_answer_passenger.phone_e164,
                is_test=False,
                started_at=started,
                ended_at=started + timedelta(seconds=20),
                duration_seconds=0,
                summary="No answer.",
                error_message="No answer (demo provider).",
            )
        )

    failure_manifest = manifest["demo_008"]
    failure_passenger = failure_manifest.passenger
    failure = CallJob(
        id="job_demo_hist_08",
        trip=trip,
        stop=destination,
        manifest_passenger=failure_manifest,
        status=CallJobStatus.FAILED,
        due_at=trip_start + timedelta(hours=4, minutes=22),
        attempt_count=1,
        max_attempts=2,
        last_error="Call failed before connecting (demo provider).",
    )
    db.add(failure)
    db.add(
        CallAttempt(
            id="att_demo_hist_08_01",
            job=failure,
            attempt_number=1,
            provider="demo",
            provider_call_id="demo_call_hist_08_01",
            status=CallStatus.FAILED,
            language=failure_manifest.language,
            recipient_phone=failure_passenger.phone_e164,
            is_test=False,
            started_at=trip_start + timedelta(hours=4, minutes=30),
            ended_at=trip_start + timedelta(hours=4, minutes=30, seconds=5),
            duration_seconds=0,
            summary="Call failed before connecting.",
            error_message="Demo provider could not connect the call.",
        )
    )


def _create(db: Session, now: datetime) -> None:
    service_date = as_ist(now).date()
    trip_start = now - timedelta(hours=6)
    trip_completed = now - timedelta(hours=1)

    trip = Trip(
        id=DEMO_TRIP_ID,
        route_name=ROUTE_NAME,
        route_code=ROUTE_CODE,
        service_name=SERVICE_NAME,
        bus_number=BUS_NUMBER,
        conductor_name=CONDUCTOR_NAME,
        conductor_phone_e164=None,
        service_date=service_date,
        scheduled_start_at=trip_start,
        actual_start_at=trip_start + timedelta(minutes=5),
        completed_at=trip_completed,
        status=TripStatus.COMPLETED,
    )
    db.add(trip)

    stops: list[TripStop] = []
    for index, (name, _offset) in enumerate(STOPS, start=1):
        scheduled = trip_start + timedelta(minutes=30 * index)
        actual = scheduled + timedelta(minutes=5)
        stops.append(
            TripStop(
                id=f"stp_demo_history_{index:02d}",
                trip=trip,
                sequence=index,
                name=name,
                scheduled_arrival_at=scheduled,
                actual_arrival_at=actual,
                departed_at=actual + timedelta(minutes=2),
                status=StopStatus.DEPARTED,
            )
        )
    db.add_all(stops)

    synthetic = [item for item in PASSENGERS if not item.live_tester]
    manifest: dict[str, ManifestPassenger] = {}
    for index, item in enumerate(synthetic, start=1):
        passenger = db.get(Passenger, f"psg_{item.key}")
        if passenger is None:
            raise RuntimeError("Run the clean pilot seed before the ops demo seed.")
        row = ManifestPassenger(
            id=f"mfp_demo_history_{index:02d}",
            trip=trip,
            passenger=passenger,
            destination_stop=stops[item.destination_index],
            seat=item.seat,
            language=item.language,
        )
        manifest[item.key] = row
        db.add(row)

    for index, spec in enumerate(CALL_SPECS):
        seed_item = next(item for item in synthetic if item.key == spec.key)
        manifest_row = manifest[spec.key]
        destination = manifest_row.destination_stop
        call_time = trip_start + timedelta(hours=1, minutes=30 * index)
        job = CallJob(
            id=f"job_demo_hist_{index + 1:02d}",
            trip=trip,
            stop=destination,
            manifest_passenger=manifest_row,
            status=CallJobStatus.COMPLETED,
            due_at=call_time - timedelta(minutes=8),
            attempt_count=1,
            max_attempts=2,
            last_error=None,
        )
        db.add(job)
        attempt = CallAttempt(
            id=f"att_demo_hist_{index + 1:02d}",
            job=job,
            attempt_number=1,
            provider="demo",
            provider_call_id=f"demo_call_hist_{index + 1:02d}",
            status=CallStatus.COMPLETED,
            language=seed_item.language,
            recipient_phone=manifest_row.passenger.phone_e164,
            is_test=False,
            started_at=call_time,
            ended_at=call_time + timedelta(seconds=92),
            duration_seconds=92,
            cost_amount=0.0,
            cost_currency="INR",
            summary=spec.note,
        )
        db.add(attempt)

        for turn_index, (speaker, text) in enumerate(
            _turns(
                spec,
                language=seed_item.language,
                name=manifest_row.passenger.name,
                stop_name=destination.name,
            ),
            start=1,
        ):
            db.add(
                CallAttemptTurn(
                    id=f"turn_demo_hist_{index + 1:02d}_{turn_index:02d}",
                    call_attempt=attempt,
                    sequence=turn_index,
                    speaker=speaker,
                    text=text,
                    language=seed_item.language,
                    at_ms=(turn_index - 1) * 6000,
                )
            )

        feedback = CallFeedback(
            id=f"fb_demo_hist_{index + 1:02d}",
            call_attempt=attempt,
            overall_rating=spec.rating,
            feedback_note=spec.note,
            stop_confirmed=spec.stop_confirmed,
            reported_stop_id=None if spec.stop_confirmed else destination.id,
            reported_stop_name=spec.reported_stop_name,
            reached_safely=spec.reached_safely,
            safety_detail=spec.safety_detail,
            callback_requested=spec.callback_requested,
            source=FeedbackSource.SIMULATOR,
            created_at=call_time + timedelta(minutes=1),
        )
        db.add(feedback)

        if spec.issue_category is not None:
            issue = Issue(
                id=f"iss_demo_hist_{index + 1:02d}",
                call_attempt=attempt,
                trip=trip,
                stop=destination,
                manifest_passenger=manifest_row,
                category=spec.issue_category,
                severity=spec.issue_severity or IssueSeverity.MEDIUM,
                description=spec.note,
                owner_name=spec.issue_owner
                if spec.issue_status != IssueStatus.OPEN
                else None,
                status=spec.issue_status or IssueStatus.OPEN,
                resolution_note=spec.resolved_note,
                resolved_at=(call_time + timedelta(hours=2))
                if spec.issue_status == IssueStatus.RESOLVED
                else None,
                created_at=call_time + timedelta(minutes=1),
            )
            db.add(issue)
            db.add(
                IssueNote(
                    id=f"inote_demo_hist_{index + 1:02d}_raised",
                    issue=issue,
                    author="BusFeed",
                    kind=IssueNoteKind.COMMENT,
                    note="Raised automatically from the passenger call.",
                    created_at=call_time + timedelta(minutes=1),
                )
            )
            if spec.issue_note:
                db.add(
                    IssueNote(
                        id=f"inote_demo_hist_{index + 1:02d}_owner",
                        issue=issue,
                        author=spec.issue_owner or "Ops Lead",
                        kind=IssueNoteKind.COMMENT,
                        note=spec.issue_note,
                        created_at=call_time + timedelta(minutes=30),
                    )
                )
            if spec.resolved_note:
                db.add(
                    IssueNote(
                        id=f"inote_demo_hist_{index + 1:02d}_resolved",
                        issue=issue,
                        author=spec.issue_owner or "Ops Lead",
                        kind=IssueNoteKind.RESOLUTION,
                        note=spec.resolved_note,
                        created_at=call_time + timedelta(hours=2),
                    )
                )

        if spec.alert_type is not None:
            alert = Alert(
                id=f"alt_demo_hist_{index + 1:02d}",
                trip=trip,
                stop=destination,
                manifest_passenger=manifest_row,
                call_attempt=attempt,
                source=AlertSource.AGENT,
                type=spec.alert_type,
                severity=spec.alert_severity or AlertSeverity.WARNING,
                status=spec.alert_status or AlertStatus.OPEN,
                message=spec.alert_message or spec.note,
                marked_stop_id=destination.id
                if spec.alert_type != AlertType.STOP_MISMATCH
                else stops[min(destination.sequence, len(stops) - 1)].id,
                reported_stop_name=spec.reported_stop_name,
                still_onboard=spec.still_onboard,
                acknowledged_by=spec.acknowledged_by
                if spec.alert_status != AlertStatus.OPEN
                else None,
                acknowledged_at=(call_time + timedelta(minutes=30))
                if spec.alert_status != AlertStatus.OPEN
                else None,
                resolved_at=None,
                created_at=call_time + timedelta(minutes=2),
            )
            db.add(alert)

        _seed_tool_events(
            db,
            attempt,
            spec,
            prefix=f"demo_hist_{index + 1:02d}",
            trip=trip,
            stop=destination,
            language=seed_item.language,
        )

    _seed_retry_jobs(db, trip, manifest, stops, trip_start)
    db.flush()


def _report(db: Session, *, created: bool) -> OpsDemoReport:
    trip = db.scalar(select(Trip).where(Trip.id == DEMO_TRIP_ID))
    if trip is None:
        raise RuntimeError("Ops demo trip is missing after seed.")
    calls = db.scalar(
        select(func.count(CallJob.id)).where(CallJob.trip_id == DEMO_TRIP_ID)
    )
    feedback = db.scalar(
        select(func.count(CallFeedback.id))
        .join(CallAttempt, CallFeedback.call_attempt_id == CallAttempt.id)
        .join(CallJob, CallAttempt.job_id == CallJob.id)
        .where(CallJob.trip_id == DEMO_TRIP_ID)
    )
    issues = db.scalar(
        select(func.count(Issue.id)).where(Issue.trip_id == DEMO_TRIP_ID)
    )
    alerts = db.scalar(
        select(func.count(Alert.id)).where(Alert.trip_id == DEMO_TRIP_ID)
    )
    return OpsDemoReport(
        created=created,
        trip_id=DEMO_TRIP_ID,
        calls=int(calls or 0),
        feedback=int(feedback or 0),
        issues=int(issues or 0),
        alerts=int(alerts or 0),
        message="Ops demo trip created."
        if created
        else "Ops demo trip already exists.",
    )


def seed_ops_demo(db: Session) -> OpsDemoReport:
    """Create one completed historical trip for the local ops demo.

    The active pilot trip is untouched. This is never seeded on the hosted
    Turso pilot.
    """
    if db.scalar(select(Trip.id).where(Trip.id == TRIP_ID)) is None:
        raise RuntimeError("Run the clean pilot seed before the ops demo seed.")
    existing = db.scalar(select(Trip.id).where(Trip.id == DEMO_TRIP_ID))
    if existing is not None:
        return _report(db, created=False)
    _create(db, utcnow())
    return _report(db, created=True)
