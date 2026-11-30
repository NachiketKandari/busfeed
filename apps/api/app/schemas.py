from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .domain.phone import normalize_e164
from .domain.schemas import WorkerHealthOut

Language = Literal["en", "hi", "mr"]
ComplaintStatus = Literal["open", "in_review", "resolved"]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    time: datetime
    database: str
    schema_revision: str | None
    db_ok: bool
    mode: str
    bolna_configured: bool
    worker: WorkerHealthOut


class SimulatorStartRequest(BaseModel):
    journey_id: str
    language: Language | None = None


class SimulatorTurnRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    language: Language | None = None


class LiveCallRequest(BaseModel):
    journey_id: str
    phone_number: str | None = None
    language: Language | None = None
    confirm: bool = False

    @field_validator("phone_number")
    @classmethod
    def clean_phone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = normalize_e164(value)
        if normalized is None:
            raise ValueError(
                "Enter an Indian mobile number, for example 9876543210 "
                "or +919876543210."
            )
        return normalized


class CampaignPatch(BaseModel):
    status: Literal["active", "paused"] | None = None
    call_window_start: str | None = None
    call_window_end: str | None = None
    max_attempts: int | None = Field(default=None, ge=1, le=5)
    retry_delay_minutes: int | None = Field(default=None, ge=5, le=1440)
    daily_cap: int | None = Field(default=None, ge=1, le=10000)
    languages: list[Language] | None = None


class QuestionPatch(BaseModel):
    id: str
    enabled: bool | None = None
    label_en: str | None = Field(default=None, min_length=3, max_length=240)
    label_hi: str | None = Field(default=None, min_length=3, max_length=240)
    label_mr: str | None = Field(default=None, min_length=3, max_length=240)
    sort_order: int | None = Field(default=None, ge=0)


class QuestionsUpdateRequest(BaseModel):
    questions: list[QuestionPatch]


class ComplaintPatch(BaseModel):
    status: ComplaintStatus


class JourneyContextRequest(BaseModel):
    call_id: str | None = None
    journey_id: str | None = None
    phone: str | None = None


class FaqRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    language: Language = "en"


class FeedbackToolRequest(BaseModel):
    call_id: str
    overall_rating: int | None = Field(default=None, ge=1, le=5)
    cleanliness_rating: int | None = Field(default=None, ge=1, le=5)
    safety_rating: int | None = Field(default=None, ge=1, le=5)
    punctuality_rating: int | None = Field(default=None, ge=1, le=5)
    bus_condition_rating: int | None = Field(default=None, ge=1, le=5)
    stops_rating: int | None = Field(default=None, ge=1, le=5)
    staff_rating: int | None = Field(default=None, ge=1, le=5)
    would_recommend: bool | None = None
    suggestion: str | None = Field(default=None, max_length=2000)


class ComplaintToolRequest(BaseModel):
    call_id: str
    category: str = Field(min_length=2, max_length=40)
    description: str = Field(min_length=2, max_length=2000)
    severity: Literal["low", "medium", "high", "critical"] = "medium"
    follow_up_requested: bool = False


class BolnaWebhookPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str | None = None
    execution_id: str | None = None
    agent_id: str | None = None
    status: str
    transcript: Any = None
    conversation: Any = None
    messages: Any = None
    extracted_data: Any = None
    summary: str | None = None
    recording_url: str | None = None
    recording_urls: Any = None
    # Bolna nests the recording under telephony_data for carrier-backed calls.
    telephony_data: dict | None = None
    call_data: dict | None = None
    conversation_duration: float | None = None
    total_cost: float | None = None
    user_data: dict | None = None
    metadata: dict | None = None
