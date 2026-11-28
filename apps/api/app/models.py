from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base
from .timeutils import utcnow


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    short_name: Mapped[str] = mapped_column(String(80))
    support_phone: Mapped[str] = mapped_column(String(40))
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata")
    brand_color: Mapped[str] = mapped_column(String(20), default="#0f3d2e")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Passenger(Base):
    __tablename__ = "passengers"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    phone_e164: Mapped[str] = mapped_column(String(32))
    is_demo_number: Mapped[bool] = mapped_column(Boolean, default=True)
    is_live_tester: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")
    preferred_language: Mapped[str] = mapped_column(String(8), default="hi")
    consent_status: Mapped[str] = mapped_column(String(24), default="granted")
    opted_out_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    journeys: Mapped[list[Journey]] = relationship(back_populates="passenger", cascade="all, delete-orphan")
    calls: Mapped[list[Call]] = relationship(back_populates="passenger", cascade="all, delete-orphan")


class Journey(Base):
    __tablename__ = "journeys"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    passenger_id: Mapped[str] = mapped_column(ForeignKey("passengers.id", ondelete="CASCADE"), index=True)
    route: Mapped[str] = mapped_column(String(160))
    origin: Mapped[str] = mapped_column(String(80))
    destination: Mapped[str] = mapped_column(String(80))
    service_name: Mapped[str] = mapped_column(String(120))
    bus_number: Mapped[str] = mapped_column(String(40))
    seat: Mapped[str] = mapped_column(String(16))
    scheduled_departure: Mapped[datetime] = mapped_column(DateTime)
    actual_departure: Mapped[datetime] = mapped_column(DateTime)
    completed_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    delay_minutes: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(24), default="completed")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    passenger: Mapped[Passenger] = relationship(back_populates="journeys")
    calls: Mapped[list[Call]] = relationship(back_populates="journey", cascade="all, delete-orphan")


class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(160))
    status: Mapped[str] = mapped_column(String(24), default="active")
    call_window_start: Mapped[str] = mapped_column(String(5), default="10:00")
    call_window_end: Mapped[str] = mapped_column(String(5), default="19:00")
    max_attempts: Mapped[int] = mapped_column(Integer, default=2)
    retry_delay_minutes: Mapped[int] = mapped_column(Integer, default=45)
    daily_cap: Mapped[int] = mapped_column(Integer, default=120)
    languages: Mapped[list] = mapped_column(JSON, default=lambda: ["en", "hi", "mr"])
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    key: Mapped[str] = mapped_column(String(40), unique=True)
    label_en: Mapped[str] = mapped_column(String(240))
    label_hi: Mapped[str] = mapped_column(String(240))
    label_mr: Mapped[str] = mapped_column(String(240))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Call(Base):
    __tablename__ = "calls"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    journey_id: Mapped[str] = mapped_column(ForeignKey("journeys.id", ondelete="CASCADE"), index=True)
    passenger_id: Mapped[str] = mapped_column(ForeignKey("passengers.id", ondelete="CASCADE"), index=True)
    campaign_id: Mapped[str] = mapped_column(String(64), default="cmpg_post_journey")
    mode: Mapped[str] = mapped_column(String(16), default="mock")
    provider: Mapped[str] = mapped_column(String(24), default="mock")
    provider_call_id: Mapped[str | None] = mapped_column(String(120), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(24), default="queued", index=True)
    language: Mapped[str] = mapped_column(String(8), default="en")
    recipient_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_test: Mapped[bool] = mapped_column(Boolean, default=False)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    sentiment: Mapped[str | None] = mapped_column(String(24), nullable=True)
    recording_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    cost_amount: Mapped[float] = mapped_column(Float, default=0.0)
    cost_currency: Mapped[str] = mapped_column(String(8), default="INR")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    journey: Mapped[Journey] = relationship(back_populates="calls")
    passenger: Mapped[Passenger] = relationship(back_populates="calls")
    feedback: Mapped[Feedback | None] = relationship(
        back_populates="call", cascade="all, delete-orphan", uselist=False
    )
    complaint: Mapped[Complaint | None] = relationship(
        back_populates="call", cascade="all, delete-orphan", uselist=False
    )
    turns: Mapped[list[CallTurn]] = relationship(
        back_populates="call", cascade="all, delete-orphan", order_by="CallTurn.sequence"
    )
    events: Mapped[list[AgentEvent]] = relationship(
        back_populates="call", cascade="all, delete-orphan", order_by="AgentEvent.id"
    )


class CallTurn(Base):
    __tablename__ = "call_turns"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    call_id: Mapped[str] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    speaker: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
    language: Mapped[str] = mapped_column(String(8), default="en")
    at_ms: Mapped[int] = mapped_column(Integer, default=0)

    call: Mapped[Call] = relationship(back_populates="turns")


class Feedback(Base):
    __tablename__ = "feedback"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    call_id: Mapped[str] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), unique=True, index=True)
    overall_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cleanliness_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    safety_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    punctuality_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bus_condition_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    stops_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    staff_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    would_recommend: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    suggestion: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    call: Mapped[Call] = relationship(back_populates="feedback")


class Complaint(Base):
    __tablename__ = "complaints"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    call_id: Mapped[str] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), unique=True, index=True)
    category: Mapped[str] = mapped_column(String(40))
    severity: Mapped[str] = mapped_column(String(16), default="medium")
    description: Mapped[str] = mapped_column(Text)
    follow_up_requested: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(24), default="open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    call: Mapped[Call] = relationship(back_populates="complaint")


class Faq(Base):
    __tablename__ = "faqs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    question: Mapped[str] = mapped_column(String(240))
    answer_en: Mapped[str] = mapped_column(Text)
    answer_hi: Mapped[str] = mapped_column(Text)
    answer_mr: Mapped[str] = mapped_column(Text)
    keywords: Mapped[list] = mapped_column(JSON, default=list)


class AgentEvent(Base):
    __tablename__ = "agent_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    call_id: Mapped[str] = mapped_column(ForeignKey("calls.id", ondelete="CASCADE"), index=True)
    tool: Mapped[str] = mapped_column(String(80))
    request: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    response: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    call: Mapped[Call] = relationship(back_populates="events")


class WebhookEvent(Base):
    __tablename__ = "webhook_events"

    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    provider: Mapped[str] = mapped_column(String(24), default="bolna")
    event_key: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(40))
    payload_hash: Mapped[str] = mapped_column(String(80))
    received_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
