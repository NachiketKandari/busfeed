from __future__ import annotations

from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator

from ..timeutils import iso_utc
from .enums import (
    AlertSeverity,
    AlertSource,
    AlertStatus,
    AlertType,
    CallJobStatus,
    CallStatus,
    ConductorAlertType,
    ExceptionType,
    Language,
    StopStatus,
    TripStatus,
)

UtcDatetime = Annotated[
    datetime,
    PlainSerializer(
        lambda value: iso_utc(value), return_type=str | None, when_used="json"
    ),
]


class SeedStopReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sequence: int = Field(ge=1)
    name: str
    scheduled_arrival_at: UtcDatetime
    actual_arrival_at: UtcDatetime | None
    status: StopStatus


class SeedPassengerReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seat: str
    name: str
    phone_masked: str
    language: Language
    destination_stop: str


class SeedReport(BaseModel):
    """Typed output of the clean-subset seed, safe to print or log."""

    model_config = ConfigDict(extra="forbid")

    trip_id: str
    route: str
    service: str
    bus_number: str
    conductor: str
    service_date: date
    status: TripStatus
    created: bool
    message: str
    calls_paused: bool
    stops: list[SeedStopReport]
    passengers: list[SeedPassengerReport]


class ConductorExceptionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    stop_id: str
    stop_name: str
    exception_type: ExceptionType
    note: str | None
    created_by: str
    created_at: UtcDatetime


class ConductorAlertOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    type: AlertType
    severity: AlertSeverity
    status: AlertStatus
    source: AlertSource
    message: str
    trip_id: str
    stop_id: str | None
    stop_name: str | None
    passenger_id: str | None
    passenger_name: str | None
    seat: str | None
    still_onboard: bool | None
    created_at: UtcDatetime
    acknowledged_at: UtcDatetime | None
    acknowledged_by: str | None


class ConductorStopOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    sequence: int
    name: str
    scheduled_arrival_at: UtcDatetime
    actual_arrival_at: UtcDatetime | None
    status: StopStatus
    passengers_destined: int = Field(ge=0)
    calls_queued: int = Field(ge=0)
    calls_completed: int = Field(ge=0)
    calls_failed: int = Field(ge=0)
    exceptions: list[ConductorExceptionOut]
    is_next: bool


class ManifestSummaryOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total: int = Field(ge=0)


class ConductorTripListItemOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    route: str
    service: str
    bus_number: str
    conductor: str
    service_date: date
    status: TripStatus
    scheduled_start_at: UtcDatetime


class ConductorTripOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    route: str
    service: str
    bus_number: str
    conductor: str
    service_date: date
    status: TripStatus
    calls_paused: bool
    next_stop_id: str | None
    stops: list[ConductorStopOut]
    alerts: list[ConductorAlertOut]
    exceptions: list[ConductorExceptionOut]
    manifest: ManifestSummaryOut
    server_time: UtcDatetime


class ArrivalResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trip_id: str
    stop_id: str
    stop_name: str
    already_arrived: bool
    calls_paused: bool
    jobs_created: int = Field(ge=0)
    jobs_queued: int = Field(ge=0)
    message: str
    trip: ConductorTripOut


class UndoArrivalResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    trip_id: str
    stop_id: str
    stop_name: str
    jobs_cancelled: int = Field(ge=0)
    jobs_kept: int = Field(ge=0)
    message: str
    trip: ConductorTripOut


class TranscriptionOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str
    language: str | None
    confidence: float | None
    provider: str


class ExceptionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exception_type: ExceptionType
    note: str | None = Field(default=None, max_length=2000)

    @field_validator("note", mode="before")
    @classmethod
    def _strip_note(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ExceptionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    exception: ConductorExceptionOut
    alert: ConductorAlertOut | None


class AlertCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: ConductorAlertType
    severity: AlertSeverity = AlertSeverity.WARNING
    message: str = Field(min_length=3, max_length=2000)
    stop_id: str | None = None
    manifest_passenger_id: str | None = None

    @field_validator("message", mode="before")
    @classmethod
    def _strip_message(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class AlertAcknowledge(BaseModel):
    model_config = ConfigDict(extra="forbid")

    acknowledged_by: str = Field(default="Conductor", min_length=1, max_length=160)

    @field_validator("acknowledged_by", mode="before")
    @classmethod
    def _strip_acknowledged_by(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class CallControlOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    calls_paused: bool
    reason: str | None
    updated_at: UtcDatetime | None


class CallPauseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def _strip_reason(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class CallAttemptOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    attempt_number: int = Field(ge=1)
    provider: str
    status: CallStatus
    recipient_phone_masked: str | None
    is_test: bool
    started_at: UtcDatetime | None
    ended_at: UtcDatetime | None
    duration_seconds: int = Field(ge=0)
    summary: str | None
    error_message: str | None


class CallJobOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    trip_id: str
    stop_id: str
    stop_name: str
    passenger_name: str
    phone_masked: str | None
    status: CallJobStatus
    due_at: UtcDatetime
    attempt_count: int = Field(ge=0)
    max_attempts: int = Field(ge=1)
    last_error: str | None
    attempts: list[CallAttemptOut]


class CallJobCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(default="Cancelled by operator", min_length=1, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def _strip_reason(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class WorkerHealthOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str
    ready: bool
    last_seen_at: UtcDatetime | None
    age_seconds: float | None
    version: str | None
