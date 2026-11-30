from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..db import Base
from ..models import Passenger
from ..timeutils import utcnow
from .enums import (
    AlertSeverity,
    AlertSource,
    AlertStatus,
    AlertType,
    CallJobStatus,
    CallStatus,
    EventSource,
    ExceptionType,
    FeedbackSource,
    IssueCategory,
    IssueNoteKind,
    IssueSeverity,
    IssueStatus,
    Language,
    StopEventType,
    StopStatus,
    TripStatus,
)
from .types import enum_type


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class Route(TimestampMixin, Base):
    """A bus route: a named origin → destination with an ordered stop list.

    A route has many trips (one trip per dated bus run). Stop times live on the
    route as offsets from departure, and each trip instantiates them.
    """

    __tablename__ = "routes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    origin: Mapped[str] = mapped_column(String(80))
    destination: Mapped[str] = mapped_column(String(80))
    service_name: Mapped[str] = mapped_column(String(120), default="")

    stops: Mapped[list[RouteStop]] = relationship(
        back_populates="route",
        cascade="all, delete-orphan",
        order_by="RouteStop.sequence",
    )
    trips: Mapped[list[Trip]] = relationship(back_populates="route")


class RouteStop(TimestampMixin, Base):
    __tablename__ = "route_stops"
    __table_args__ = (
        UniqueConstraint("route_id", "sequence", name="route_stop_sequence"),
        UniqueConstraint("route_id", "name", name="route_stop_name"),
        CheckConstraint("offset_minutes >= 0", name="route_stop_offset_non_negative"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    route_id: Mapped[str] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(120))
    offset_minutes: Mapped[int] = mapped_column(Integer, default=0)

    route: Mapped[Route] = relationship(back_populates="stops")


class Trip(TimestampMixin, Base):
    __tablename__ = "trips"
    __table_args__ = (
        Index("ix_trips_status_service_date", "status", "service_date"),
        CheckConstraint(
            "scheduled_start_at <= completed_at OR completed_at IS NULL",
            name="trip_time_order",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    route_id: Mapped[str | None] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Snapshot of the route at scheduling time, so historical trips keep their
    # labels if a route is renamed later.
    route_name: Mapped[str] = mapped_column(String(160))
    route_code: Mapped[str] = mapped_column(String(40))
    service_name: Mapped[str] = mapped_column(String(120))
    bus_number: Mapped[str] = mapped_column(String(40))
    conductor_name: Mapped[str] = mapped_column(String(160))
    conductor_phone_e164: Mapped[str | None] = mapped_column(String(32), nullable=True)
    service_date: Mapped[date] = mapped_column(Date, index=True)
    scheduled_start_at: Mapped[datetime] = mapped_column(DateTime)
    actual_start_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[TripStatus] = mapped_column(
        enum_type(TripStatus, "trip_status"), default=TripStatus.SCHEDULED
    )

    stops: Mapped[list[TripStop]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
        order_by="TripStop.sequence",
    )
    route: Mapped[Route | None] = relationship(back_populates="trips")
    manifest: Mapped[list[ManifestPassenger]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
        order_by="ManifestPassenger.seat",
    )
    call_jobs: Mapped[list[CallJob]] = relationship(
        back_populates="trip", cascade="all, delete-orphan"
    )
    issues: Mapped[list[Issue]] = relationship(
        back_populates="trip", cascade="all, delete-orphan"
    )
    alerts: Mapped[list[Alert]] = relationship(
        back_populates="trip", cascade="all, delete-orphan"
    )
    audit_events: Mapped[list[AuditEvent]] = relationship(
        back_populates="trip",
        cascade="all, delete-orphan",
        order_by="AuditEvent.created_at",
    )


class TripStop(TimestampMixin, Base):
    __tablename__ = "trip_stops"
    __table_args__ = (
        UniqueConstraint("trip_id", "sequence", name="trip_stop_sequence"),
        UniqueConstraint("trip_id", "name", name="trip_stop_name"),
        Index("ix_trip_stops_trip_status", "trip_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trip_id: Mapped[str] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(120))
    scheduled_arrival_at: Mapped[datetime] = mapped_column(DateTime)
    actual_arrival_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    departed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[StopStatus] = mapped_column(
        enum_type(StopStatus, "stop_status"), default=StopStatus.PENDING
    )

    trip: Mapped[Trip] = relationship(back_populates="stops")
    destined_passengers: Mapped[list[ManifestPassenger]] = relationship(
        back_populates="destination_stop"
    )
    events: Mapped[list[StopEvent]] = relationship(
        back_populates="stop", cascade="all, delete-orphan"
    )
    call_jobs: Mapped[list[CallJob]] = relationship(back_populates="stop")
    issues: Mapped[list[Issue]] = relationship(back_populates="stop")
    alerts: Mapped[list[Alert]] = relationship(
        back_populates="stop", foreign_keys="Alert.stop_id"
    )


class ManifestPassenger(Base):
    __tablename__ = "manifest_passengers"
    __table_args__ = (
        UniqueConstraint("trip_id", "passenger_id", name="manifest_trip_passenger"),
        UniqueConstraint("trip_id", "seat", name="manifest_trip_seat"),
        Index("ix_manifest_trip_destination", "trip_id", "destination_stop_id"),
        CheckConstraint("seat <> ''", name="manifest_seat_not_empty"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trip_id: Mapped[str] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    passenger_id: Mapped[str] = mapped_column(
        ForeignKey("passengers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    destination_stop_id: Mapped[str] = mapped_column(
        ForeignKey("trip_stops.id", ondelete="RESTRICT"), nullable=False
    )
    seat: Mapped[str] = mapped_column(String(16))
    language: Mapped[Language] = mapped_column(
        enum_type(Language, "language"), default=Language.HI
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False
    )

    trip: Mapped[Trip] = relationship(back_populates="manifest")
    passenger: Mapped[Passenger] = relationship()
    destination_stop: Mapped[TripStop] = relationship(
        back_populates="destined_passengers"
    )
    call_jobs: Mapped[list[CallJob]] = relationship(back_populates="manifest_passenger")
    issues: Mapped[list[Issue]] = relationship(back_populates="manifest_passenger")
    alerts: Mapped[list[Alert]] = relationship(back_populates="manifest_passenger")


class StopEvent(Base):
    __tablename__ = "stop_events"
    __table_args__ = (
        Index("ix_stop_events_trip_created", "trip_id", "created_at"),
        CheckConstraint(
            "event_type <> 'exception' OR exception_type IS NOT NULL",
            name="stop_event_exception_type_required",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trip_id: Mapped[str] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    stop_id: Mapped[str] = mapped_column(
        ForeignKey("trip_stops.id", ondelete="CASCADE"), index=True, nullable=False
    )
    event_type: Mapped[StopEventType] = mapped_column(
        enum_type(StopEventType, "stop_event_type")
    )
    exception_type: Mapped[ExceptionType | None] = mapped_column(
        enum_type(ExceptionType, "exception_type"), nullable=True
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str] = mapped_column(String(160), default="conductor")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False
    )

    trip: Mapped[Trip] = relationship()
    stop: Mapped[TripStop] = relationship(back_populates="events")


class AuditEvent(Base):
    """A durable, append-only record of an operator or conductor action.

    Stop events describe the trip's domain state; this table is the change log
    that answers "who changed what, and when" for the trip activity page.
    """

    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_trip_created", "trip_id", "created_at"),
        Index("ix_audit_events_action", "action"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trip_id: Mapped[str] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    action: Mapped[str] = mapped_column(String(64))
    actor: Mapped[str] = mapped_column(String(160), default="operations")
    summary: Mapped[str] = mapped_column(String(300))
    details: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False
    )

    trip: Mapped[Trip] = relationship(back_populates="audit_events")


class CallJob(TimestampMixin, Base):
    __tablename__ = "call_jobs"
    __table_args__ = (
        UniqueConstraint(
            "trip_id",
            "stop_id",
            "manifest_passenger_id",
            name="call_job_trip_stop_passenger",
        ),
        Index("ix_call_jobs_status_due", "status", "due_at"),
        CheckConstraint(
            "attempt_count >= 0", name="call_job_attempt_count_non_negative"
        ),
        CheckConstraint("max_attempts >= 1", name="call_job_max_attempts_positive"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    trip_id: Mapped[str] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    stop_id: Mapped[str] = mapped_column(
        ForeignKey("trip_stops.id", ondelete="CASCADE"), index=True, nullable=False
    )
    manifest_passenger_id: Mapped[str] = mapped_column(
        ForeignKey("manifest_passengers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[CallJobStatus] = mapped_column(
        enum_type(CallJobStatus, "call_job_status"), default=CallJobStatus.SCHEDULED
    )
    due_at: Mapped[datetime] = mapped_column(DateTime)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=2)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)

    trip: Mapped[Trip] = relationship(back_populates="call_jobs")
    stop: Mapped[TripStop] = relationship(back_populates="call_jobs")
    manifest_passenger: Mapped[ManifestPassenger] = relationship(
        back_populates="call_jobs"
    )
    attempts: Mapped[list[CallAttempt]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="CallAttempt.attempt_number",
    )


class CallAttempt(TimestampMixin, Base):
    __tablename__ = "call_attempts"
    __table_args__ = (
        UniqueConstraint("job_id", "attempt_number", name="call_attempt_job_number"),
        CheckConstraint("attempt_number >= 1", name="call_attempt_number_positive"),
        CheckConstraint(
            "duration_seconds >= 0", name="call_attempt_duration_non_negative"
        ),
        CheckConstraint("cost_amount >= 0", name="call_attempt_cost_non_negative"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    job_id: Mapped[str] = mapped_column(
        ForeignKey("call_jobs.id", ondelete="CASCADE"), nullable=False
    )
    attempt_number: Mapped[int] = mapped_column(Integer)
    provider: Mapped[str] = mapped_column(String(32), default="bolna")
    provider_call_id: Mapped[str | None] = mapped_column(
        String(160), unique=True, nullable=True
    )
    status: Mapped[CallStatus] = mapped_column(
        enum_type(CallStatus, "call_status"), default=CallStatus.QUEUED, index=True
    )
    language: Mapped[Language] = mapped_column(
        enum_type(Language, "language"), default=Language.HI
    )
    recipient_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_test: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True, index=True
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    cost_amount: Mapped[float] = mapped_column(Float, default=0.0)
    cost_currency: Mapped[str] = mapped_column(String(8), default="INR")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Provider-hosted recording of the call, if the provider returned one.
    # Links expire on the provider side; we store the URL, not the audio.
    recording_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Selected provider fields for audit. Never the phone number or key.
    provider_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    job: Mapped[CallJob] = relationship(back_populates="attempts")
    turns: Mapped[list[CallAttemptTurn]] = relationship(
        back_populates="call_attempt",
        cascade="all, delete-orphan",
        order_by="CallAttemptTurn.sequence",
    )
    feedback: Mapped[CallFeedback | None] = relationship(
        back_populates="call_attempt", cascade="all, delete-orphan", uselist=False
    )
    issue: Mapped[Issue | None] = relationship(
        back_populates="call_attempt", cascade="all, delete-orphan", uselist=False
    )
    alerts: Mapped[list[Alert]] = relationship(back_populates="call_attempt")
    tool_events: Mapped[list[ToolEvent]] = relationship(
        back_populates="call_attempt",
        cascade="all, delete-orphan",
        order_by="ToolEvent.id",
    )


class CallAttemptTurn(Base):
    __tablename__ = "call_attempt_turns"
    __table_args__ = (
        UniqueConstraint(
            "call_attempt_id", "sequence", name="call_attempt_turn_sequence"
        ),
        CheckConstraint(
            "sequence >= 0", name="call_attempt_turn_sequence_non_negative"
        ),
        CheckConstraint("at_ms >= 0", name="call_attempt_turn_at_ms_non_negative"),
    )

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    call_attempt_id: Mapped[str] = mapped_column(
        ForeignKey("call_attempts.id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer)
    speaker: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
    language: Mapped[Language] = mapped_column(
        enum_type(Language, "language"), default=Language.HI
    )
    at_ms: Mapped[int] = mapped_column(Integer, default=0)

    call_attempt: Mapped[CallAttempt] = relationship(back_populates="turns")


class CallFeedback(TimestampMixin, Base):
    __tablename__ = "call_feedback"
    __table_args__ = (
        CheckConstraint(
            "overall_rating IS NULL OR (overall_rating >= 1 AND overall_rating <= 5)",
            name="call_feedback_rating_range",
        ),
    )

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    call_attempt_id: Mapped[str] = mapped_column(
        ForeignKey("call_attempts.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    overall_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    feedback_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    stop_confirmed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    reported_stop_id: Mapped[str | None] = mapped_column(
        ForeignKey("trip_stops.id", ondelete="SET NULL"), nullable=True
    )
    reported_stop_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reached_safely: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    safety_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    callback_requested: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    source: Mapped[FeedbackSource] = mapped_column(
        enum_type(FeedbackSource, "feedback_source"), default=FeedbackSource.AGENT
    )

    call_attempt: Mapped[CallAttempt] = relationship(back_populates="feedback")
    reported_stop: Mapped[TripStop | None] = relationship()


class Issue(TimestampMixin, Base):
    __tablename__ = "issues"
    __table_args__ = (
        CheckConstraint(
            "status <> 'resolved' OR "
            "(owner_name IS NOT NULL AND resolution_note IS NOT NULL AND resolved_at IS NOT NULL)",
            name="issue_resolution_required",
        ),
        Index("ix_issues_status_severity", "status", "severity"),
        Index("ix_issues_created_at", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    call_attempt_id: Mapped[str | None] = mapped_column(
        ForeignKey("call_attempts.id", ondelete="SET NULL"),
        unique=True,
        index=True,
        nullable=True,
    )
    trip_id: Mapped[str] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stop_id: Mapped[str] = mapped_column(
        ForeignKey("trip_stops.id", ondelete="CASCADE"), index=True, nullable=False
    )
    manifest_passenger_id: Mapped[str] = mapped_column(
        ForeignKey("manifest_passengers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    category: Mapped[IssueCategory] = mapped_column(
        enum_type(IssueCategory, "issue_category")
    )
    severity: Mapped[IssueSeverity] = mapped_column(
        enum_type(IssueSeverity, "issue_severity"), default=IssueSeverity.MEDIUM
    )
    description: Mapped[str] = mapped_column(Text)
    owner_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    status: Mapped[IssueStatus] = mapped_column(
        enum_type(IssueStatus, "issue_status"), default=IssueStatus.OPEN
    )
    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    call_attempt: Mapped[CallAttempt | None] = relationship(back_populates="issue")
    trip: Mapped[Trip] = relationship(back_populates="issues")
    stop: Mapped[TripStop] = relationship(back_populates="issues")
    manifest_passenger: Mapped[ManifestPassenger] = relationship(
        back_populates="issues"
    )
    notes: Mapped[list[IssueNote]] = relationship(
        back_populates="issue",
        cascade="all, delete-orphan",
        order_by="IssueNote.created_at",
    )


class IssueNote(Base):
    __tablename__ = "issue_notes"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    issue_id: Mapped[str] = mapped_column(
        ForeignKey("issues.id", ondelete="CASCADE"), index=True, nullable=False
    )
    author: Mapped[str] = mapped_column(String(160))
    kind: Mapped[IssueNoteKind] = mapped_column(
        enum_type(IssueNoteKind, "issue_note_kind"), default=IssueNoteKind.COMMENT
    )
    note: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False
    )

    issue: Mapped[Issue] = relationship(back_populates="notes")


class Alert(TimestampMixin, Base):
    __tablename__ = "alerts"
    __table_args__ = (
        CheckConstraint(
            "status = 'open' OR acknowledged_at IS NOT NULL",
            name="alert_acknowledged_at_required",
        ),
        Index("ix_alerts_status_severity", "status", "severity"),
        Index("ix_alerts_trip_created", "trip_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    trip_id: Mapped[str] = mapped_column(
        ForeignKey("trips.id", ondelete="CASCADE"), nullable=False
    )
    stop_id: Mapped[str | None] = mapped_column(
        ForeignKey("trip_stops.id", ondelete="SET NULL"), index=True, nullable=True
    )
    manifest_passenger_id: Mapped[str | None] = mapped_column(
        ForeignKey("manifest_passengers.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    call_attempt_id: Mapped[str | None] = mapped_column(
        ForeignKey("call_attempts.id", ondelete="SET NULL"), index=True, nullable=True
    )
    source: Mapped[AlertSource] = mapped_column(
        enum_type(AlertSource, "alert_source"), default=AlertSource.SYSTEM
    )
    type: Mapped[AlertType] = mapped_column(enum_type(AlertType, "alert_type"))
    severity: Mapped[AlertSeverity] = mapped_column(
        enum_type(AlertSeverity, "alert_severity"), default=AlertSeverity.WARNING
    )
    status: Mapped[AlertStatus] = mapped_column(
        enum_type(AlertStatus, "alert_status"), default=AlertStatus.OPEN
    )
    message: Mapped[str] = mapped_column(Text)
    marked_stop_id: Mapped[str | None] = mapped_column(
        ForeignKey("trip_stops.id", ondelete="SET NULL"), nullable=True
    )
    reported_stop_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    still_onboard: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(160), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    trip: Mapped[Trip] = relationship(back_populates="alerts")
    stop: Mapped[TripStop | None] = relationship(
        back_populates="alerts", foreign_keys=[stop_id]
    )
    manifest_passenger: Mapped[ManifestPassenger | None] = relationship(
        back_populates="alerts"
    )
    call_attempt: Mapped[CallAttempt | None] = relationship(back_populates="alerts")
    marked_stop: Mapped[TripStop | None] = relationship(foreign_keys=[marked_stop_id])


class ToolEvent(Base):
    __tablename__ = "tool_events"
    __table_args__ = (
        Index("ix_tool_events_call_created", "call_attempt_id", "created_at"),
        CheckConstraint(
            "latency_ms IS NULL OR latency_ms >= 0",
            name="tool_event_latency_non_negative",
        ),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    call_attempt_id: Mapped[str] = mapped_column(
        ForeignKey("call_attempts.id", ondelete="CASCADE"), nullable=False
    )
    tool: Mapped[str] = mapped_column(String(80))
    request: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    response: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source: Mapped[EventSource] = mapped_column(
        enum_type(EventSource, "event_source"), default=EventSource.AGENT
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False
    )

    call_attempt: Mapped[CallAttempt] = relationship(back_populates="tool_events")


class CallControl(Base):
    """Global outbound-call switch. One row, id ``default``."""

    __tablename__ = "pilot_controls"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default="default")
    calls_paused: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    paused_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    paused_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class WorkerHeartbeat(Base):
    __tablename__ = "worker_heartbeats"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default="worker")
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False
    )
    version: Mapped[str] = mapped_column(String(32), default="0.1.0")
    status: Mapped[str] = mapped_column(String(32), default="idle")


class StoredWebhook(Base):
    """Compressed raw provider payload for audit and reprocessing.

    The Bolna end-of-call webhook is large. Only the gzip bytes are stored; the
    parsed values live in the normal feedback/issue/alert tables. Terminal
    events are stored by default so interim status chatter does not grow the DB.
    """

    __tablename__ = "stored_webhooks"
    __table_args__ = (
        UniqueConstraint("event_key", name="uq_stored_webhooks_event_key"),
        Index("ix_stored_webhooks_attempt_created", "call_attempt_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    event_key: Mapped[str] = mapped_column(String(160), index=True)
    provider: Mapped[str] = mapped_column(String(24), default="bolna")
    call_attempt_id: Mapped[str | None] = mapped_column(
        ForeignKey("call_attempts.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(String(40))
    content_encoding: Mapped[str] = mapped_column(String(16), default="gzip")
    payload_sha256: Mapped[str] = mapped_column(String(64))
    payload_bytes: Mapped[int] = mapped_column(Integer)
    compressed_bytes: Mapped[int] = mapped_column(Integer)
    payload_blob: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False
    )
