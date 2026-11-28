from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .enums import IssueCategory, IssueSeverity, Language


def _strip(value: object) -> object:
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    return value


def _blank_to_none(value: object) -> object:
    if isinstance(value, str) and value.strip().lower() in {
        "",
        "none",
        "null",
        "n/a",
        "na",
    }:
        return None
    return value


def _blank_to_false(value: object) -> object:
    if isinstance(value, str) and value.strip().lower() in {
        "",
        "none",
        "null",
        "n/a",
        "na",
    }:
        return False
    return value


class AgentContextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_attempt_id: str = Field(min_length=1, max_length=64)

    @field_validator("call_attempt_id", mode="before")
    @classmethod
    def _clean_attempt_id(cls, value: object) -> object:
        return _strip(value)


class AgentContextStop(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    sequence: int


class AgentContextOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_attempt_id: str
    job_id: str
    trip_id: str
    route: str
    service_name: str
    bus_number: str
    conductor_name: str
    company_name: str
    stop: AgentContextStop
    passenger_first_name: str
    seat: str
    language: Language
    attempt_number: int = Field(ge=1)
    is_test: bool
    late_night: bool
    ask_safety: bool
    calls_paused: bool
    has_feedback: bool
    has_issue: bool
    stops: list[AgentContextStop]


class PilotFeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_attempt_id: str = Field(min_length=1, max_length=64)
    overall_rating: int | None = Field(default=None, ge=1, le=5)
    feedback_note: str | None = Field(default=None, max_length=2000)
    stop_confirmed: bool | None = None
    reported_stop_name: str | None = Field(default=None, max_length=120)
    reached_safely: bool | None = None
    safety_detail: str | None = Field(default=None, max_length=2000)
    callback_requested: bool = False
    issue_category: IssueCategory | None = None
    issue_description: str | None = Field(default=None, max_length=2000)
    issue_severity: IssueSeverity | None = None

    @field_validator(
        "call_attempt_id",
        "feedback_note",
        "reported_stop_name",
        "safety_detail",
        "issue_description",
        mode="before",
    )
    @classmethod
    def _clean_text(cls, value: object) -> object:
        return _strip(value)

    @field_validator(
        "overall_rating",
        "stop_confirmed",
        "reached_safely",
        "issue_category",
        "issue_severity",
        mode="before",
    )
    @classmethod
    def _blank_optional(cls, value: object) -> object:
        return _blank_to_none(value)

    @field_validator("callback_requested", mode="before")
    @classmethod
    def _blank_callback(cls, value: object) -> object:
        return _blank_to_false(value)

    @model_validator(mode="after")
    def _require_a_signal(self) -> PilotFeedbackRequest:
        if (
            self.overall_rating is None
            and self.feedback_note is None
            and self.stop_confirmed is None
            and self.reported_stop_name is None
            and self.reached_safely is None
            and self.safety_detail is None
            and not self.callback_requested
            and self.issue_category is None
        ):
            raise ValueError("Provide at least one feedback field.")
        return self


class StopMismatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_attempt_id: str = Field(min_length=1, max_length=64)
    reported_stop_name: str | None = Field(default=None, max_length=120)
    reported_stop_id: str | None = Field(default=None, max_length=64)
    still_onboard: bool | None = None
    detail: str | None = Field(default=None, max_length=2000)

    @field_validator(
        "call_attempt_id",
        "reported_stop_name",
        "reported_stop_id",
        "detail",
        mode="before",
    )
    @classmethod
    def _clean_text(cls, value: object) -> object:
        return _strip(value)

    @field_validator("still_onboard", mode="before")
    @classmethod
    def _blank_optional(cls, value: object) -> object:
        return _blank_to_none(value)

    @model_validator(mode="after")
    def _require_reported_stop(self) -> StopMismatchRequest:
        if not self.reported_stop_name and not self.reported_stop_id:
            raise ValueError("reported_stop_name or reported_stop_id is required.")
        return self


class SafetyFlagRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    call_attempt_id: str = Field(min_length=1, max_length=64)
    detail: str = Field(min_length=3, max_length=2000)
    still_onboard: bool | None = None

    @field_validator("call_attempt_id", "detail", mode="before")
    @classmethod
    def _clean_text(cls, value: object) -> object:
        return _strip(value)

    @field_validator("still_onboard", mode="before")
    @classmethod
    def _blank_optional(cls, value: object) -> object:
        return _blank_to_none(value)


class AgentToolResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    saved: bool = True
    call_attempt_id: str
    feedback_id: str | None = None
    issue_id: str | None = None
    alert_id: str | None = None
