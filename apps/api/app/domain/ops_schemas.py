from __future__ import annotations

from datetime import date, time
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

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
from .schemas import ConductorExceptionOut, UtcDatetime, WorkerHealthOut


class OpsTripRefOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    route: str
    service: str
    bus_number: str
    conductor: str
    service_date: date
    status: TripStatus
    next_stop_name: str | None


class OpsStopRefOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    sequence: int
    name: str
    status: StopStatus


class OpsPersonOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    phone_masked: str
    seat: str | None
    language: Language


class OpsTurnOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sequence: int
    speaker: str
    text: str
    language: Language
    at_ms: int


class OpsToolEventOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    tool: str
    source: EventSource
    latency_ms: int | None
    error: str | None
    created_at: UtcDatetime


class OpsIssueBriefOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    category: IssueCategory
    severity: IssueSeverity
    status: IssueStatus
    description: str
    owner_name: str | None
    created_at: UtcDatetime
    resolved_at: UtcDatetime | None


class OpsAlertOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    type: AlertType
    severity: AlertSeverity
    status: AlertStatus
    source: AlertSource
    message: str
    trip_id: str
    trip_route: str
    stop_id: str | None
    stop_name: str | None
    passenger_id: str | None
    passenger_name: str | None
    seat: str | None
    still_onboard: bool | None
    reported_stop_name: str | None
    created_at: UtcDatetime
    acknowledged_at: UtcDatetime | None
    acknowledged_by: str | None
    resolved_at: UtcDatetime | None


class OpsFeedbackBriefOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    overall_rating: int | None
    feedback_note: str | None
    stop_confirmed: bool | None
    reported_stop_name: str | None
    reached_safely: bool | None
    safety_detail: str | None
    callback_requested: bool
    source: FeedbackSource
    created_at: UtcDatetime


class OpsFeedbackSummaryOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_id: str
    trip_id: str
    trip_route: str
    trip_service: str
    passenger_id: str
    passenger_name: str
    passenger_phone_masked: str
    seat: str
    language: Language
    stop_id: str
    stop_name: str
    overall_rating: int | None
    feedback_note: str | None
    stop_confirmed: bool | None
    reported_stop_name: str | None
    reached_safely: bool | None
    callback_requested: bool
    source: FeedbackSource
    issue_id: str | None
    issue_category: IssueCategory | None
    issue_severity: IssueSeverity | None
    issue_status: IssueStatus | None
    created_at: UtcDatetime
    call_status: CallStatus
    provider: str


class OpsFeedbackDetailOut(OpsFeedbackSummaryOut):
    trip: OpsTripRefOut
    stop: OpsStopRefOut
    conductor: str
    bus_number: str
    duration_seconds: int
    recording_url: str | None = None
    transcript: list[OpsTurnOut]
    issue: OpsIssueBriefOut | None
    alerts: list[OpsAlertOut]
    tool_events: list[OpsToolEventOut]


class OpsIssueListItemOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    trip_id: str
    trip_route: str
    stop_id: str
    stop_name: str
    passenger_id: str
    passenger_name: str
    seat: str
    category: IssueCategory
    severity: IssueSeverity
    status: IssueStatus
    description: str
    owner_name: str | None
    resolution_note: str | None
    created_at: UtcDatetime
    resolved_at: UtcDatetime | None
    call_id: str | None


class OpsIssueNoteOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    author: str
    kind: IssueNoteKind
    note: str
    created_at: UtcDatetime


class OpsIssueDetailOut(OpsIssueListItemOut):
    trip: OpsTripRefOut
    stop: OpsStopRefOut
    passenger: OpsPersonOut
    feedback: OpsFeedbackBriefOut | None
    transcript: list[OpsTurnOut]
    alerts: list[OpsAlertOut]
    notes: list[OpsIssueNoteOut]
    call_status: CallStatus | None
    provider: str | None
    duration_seconds: int | None
    recording_url: str | None = None


class OpsIssueUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    owner_name: str | None = Field(default=None, max_length=160)
    status: IssueStatus | None = None
    resolution_note: str | None = Field(default=None, max_length=4000)

    @field_validator("owner_name", "resolution_note", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class OpsIssueUpdateResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    issue: OpsIssueDetailOut
    message: str


class OpsTripStopOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    sequence: int
    name: str
    scheduled_arrival_at: UtcDatetime
    actual_arrival_at: UtcDatetime | None
    departed_at: UtcDatetime | None
    status: StopStatus
    passengers_destined: int = Field(ge=0)
    calls_queued: int = Field(ge=0)
    calls_completed: int = Field(ge=0)
    calls_failed: int = Field(ge=0)
    issues_open: int = Field(ge=0)
    alerts_open: int = Field(ge=0)


class OpsManifestRowOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manifest_passenger_id: str
    passenger_id: str
    name: str
    seat: str
    phone_masked: str
    language: Language
    destination_stop_id: str
    destination_stop_name: str
    call_job_id: str | None = None
    call_status: CallJobStatus | None = None
    can_call: bool = True
    call_block_reason: str | None = None


class OpsManifestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=160)
    phone: str = Field(min_length=8, max_length=32)
    destination_stop_id: str = Field(min_length=1, max_length=64)
    seat: str | None = Field(default=None, max_length=16)
    language: Language = Language.HI
    actor: str = Field(default="Ops Lead", min_length=1, max_length=160)

    @field_validator(
        "name", "phone", "destination_stop_id", "seat", "actor", mode="before"
    )
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class OpsManifestCreateResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    row: OpsManifestRowOut
    message: str


class OpsCallAttemptOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    attempt_number: int = Field(ge=1)
    provider: str
    status: CallStatus
    started_at: UtcDatetime | None
    ended_at: UtcDatetime | None
    duration_seconds: int = Field(ge=0)
    summary: str | None
    error_message: str | None
    has_feedback: bool


class OpsCallJobOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    stop_id: str
    stop_name: str
    passenger_name: str
    phone_masked: str
    status: CallJobStatus
    due_at: UtcDatetime
    attempt_count: int = Field(ge=0)
    max_attempts: int = Field(ge=1)
    last_error: str | None
    attempts: list[OpsCallAttemptOut]


class OpsCallNowResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job: OpsCallJobOut
    message: str


class OpsTripListItemOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    route: str
    service: str
    bus_number: str
    conductor: str
    service_date: date
    status: TripStatus
    stops_total: int = Field(ge=0)
    stops_completed: int = Field(ge=0)
    next_stop_name: str | None
    manifest_total: int = Field(ge=0)
    calls_completed: int = Field(ge=0)
    calls_queued: int = Field(ge=0)
    calls_failed: int = Field(ge=0)
    open_issues: int = Field(ge=0)
    open_alerts: int = Field(ge=0)
    urgent_alerts: int = Field(ge=0)


class OpsTripDetailOut(OpsTripListItemOut):
    scheduled_start_at: UtcDatetime
    actual_start_at: UtcDatetime | None
    completed_at: UtcDatetime | None
    stops: list[OpsTripStopOut]
    manifest: list[OpsManifestRowOut]
    calls: list[OpsCallJobOut]
    issues: list[OpsIssueListItemOut]
    alerts: list[OpsAlertOut]
    exceptions: list[ConductorExceptionOut]
    calls_paused: bool
    server_time: UtcDatetime


class OpsTripStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: TripStatus
    note: str | None = Field(default=None, max_length=200)

    @field_validator("note", mode="before")
    @classmethod
    def _strip_note(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class OpsTripStatusUpdateResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trip: OpsTripDetailOut
    message: str
    jobs_cancelled: int = Field(ge=0)


class OpsStopUndoResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trip_id: str
    stop_id: str
    stop_name: str
    jobs_cancelled: int = Field(ge=0)
    jobs_kept: int = Field(ge=0)
    message: str


class OpsAuditEventOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    trip_id: str
    action: str
    actor: str
    summary: str
    details: dict[str, Any] | None
    created_at: UtcDatetime


class OpsHomeStatsOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    open_urgent_alerts: int = Field(ge=0)
    open_issues: int = Field(ge=0)
    calls_completed_today: int = Field(ge=0)
    feedback_today: int = Field(ge=0)
    avg_rating_today: float | None
    trips_today: int = Field(ge=0)


class OpsCallBudgetOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    configured_inr: float | None
    wallet_usd: float | None
    wallet_inr: float | None
    usd_inr_rate: float = Field(gt=0)
    spent_inr: float
    remaining_inr: float | None
    talked_minutes: float
    rate_per_minute_inr: float | None
    remaining_minutes: int | None
    calls_completed: int = Field(ge=0)
    avg_cost_per_call_inr: float | None
    calls_left: int | None
    per_call_cap_seconds: int = Field(gt=0)


class OpsHomeOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    server_time: UtcDatetime
    calls_paused: bool
    pause_reason: str | None
    worker: WorkerHealthOut
    urgent_alerts: list[OpsAlertOut]
    attention_issues: list[OpsIssueListItemOut]
    today_trips: list[OpsTripListItemOut]
    recent_feedback: list[OpsFeedbackSummaryOut]
    stats: OpsHomeStatsOut
    budget: OpsCallBudgetOut


class OpsAlertAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor: str = Field(default="Ops Lead", min_length=1, max_length=160)

    @field_validator("actor", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


# ---------------------------------------------------------------------------
# Routes and trip scheduling
# ---------------------------------------------------------------------------


class RouteStopIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    offset_minutes: int = Field(default=0, ge=0)

    @field_validator("name", mode="before")
    @classmethod
    def _strip_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class RouteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=40)
    name: str = Field(min_length=1, max_length=160)
    origin: str = Field(min_length=1, max_length=80)
    destination: str = Field(min_length=1, max_length=80)
    service_name: str = Field(default="", max_length=120)
    stops: list[RouteStopIn] = Field(min_length=2)

    @field_validator("code", "name", "origin", "destination", "service_name", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class RouteStopOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    sequence: int = Field(ge=0)
    name: str
    offset_minutes: int = Field(ge=0)


class RouteOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    code: str
    name: str
    origin: str
    destination: str
    service_name: str
    stops: list[RouteStopOut]
    trips_count: int = Field(ge=0)


class TripCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    route_id: str = Field(min_length=1, max_length=64)
    service_date: date
    departure: time
    bus_number: str = Field(min_length=1, max_length=40)
    conductor_name: str = Field(min_length=1, max_length=160)
    conductor_phone: str | None = Field(default=None, max_length=32)

    @field_validator("route_id", "bus_number", "conductor_name", mode="before")
    @classmethod
    def _strip(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value
