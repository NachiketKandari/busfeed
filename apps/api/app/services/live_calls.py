from __future__ import annotations

import hashlib
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..domain.enums import CallStatus, Language
from ..domain.models import CallAttempt, CallAttemptTurn
from ..models import WebhookEvent
from ..schemas import BolnaWebhookPayload
from .call_jobs import (
    PENDING_CALL_STATUSES,
    TERMINAL_CALL_STATUSES,
    CallResult,
    finalize_live_attempt,
)
from .pilot_events import (
    apply_post_call_extraction,
    apply_post_call_transcript_fallback,
)
from .webhook_store import store_webhook_payload


class UnknownWebhookStatus(ValueError):
    pass


def normalize_status(status: str | None) -> CallStatus:
    value = (status or "").lower().replace("_", "-")
    mapping = {
        "queued": CallStatus.QUEUED,
        "initiated": CallStatus.RINGING,
        "ringing": CallStatus.RINGING,
        "in-progress": CallStatus.IN_PROGRESS,
        "inprogress": CallStatus.IN_PROGRESS,
        # Bolna hangs up before it posts the final transcript. Keeping this
        # pending avoids finalizing a call before the completed event arrives.
        "call-disconnected": CallStatus.IN_PROGRESS,
        "completed": CallStatus.COMPLETED,
        "no-answer": CallStatus.NO_ANSWER,
        "noanswer": CallStatus.NO_ANSWER,
        "busy": CallStatus.NO_ANSWER,
        "declined": CallStatus.DECLINED,
        "failed": CallStatus.FAILED,
        "error": CallStatus.FAILED,
        "canceled": CallStatus.FAILED,
        "cancelled": CallStatus.FAILED,
    }
    normalized = mapping.get(value)
    if normalized is None:
        raise UnknownWebhookStatus(f"Unknown Bolna status: {status!r}")
    return normalized


def _execution_id(payload: BolnaWebhookPayload) -> str | None:
    return payload.execution_id or payload.id


def _find_attempt(
    db: Session, payload: BolnaWebhookPayload, execution_id: str | None
) -> CallAttempt | None:
    user_data = payload.user_data or {}
    attempt_id = user_data.get("call_attempt_id") or user_data.get("attempt_id")
    attempt = db.get(CallAttempt, str(attempt_id)) if attempt_id else None
    if attempt is None and execution_id:
        attempt = db.scalar(
            select(CallAttempt).where(CallAttempt.provider_call_id == execution_id)
        )
    if (
        attempt is not None
        and execution_id
        and attempt.provider_call_id
        and attempt.provider_call_id != execution_id
    ):
        raise ValueError("Webhook execution id does not match the call attempt.")
    return attempt


def _add_event(db: Session, event_key: str, status: str, raw: bytes) -> WebhookEvent:
    event = WebhookEvent(
        id=f"wh_{uuid4().hex}",
        event_key=event_key,
        status=status,
        payload_hash=hashlib.sha256(raw).hexdigest(),
    )
    db.add(event)
    return event


def _provider_data(payload: BolnaWebhookPayload) -> dict[str, Any]:
    user_data = {
        key: value
        for key, value in (payload.user_data or {}).items()
        if key not in {"phone", "recipient_phone_number", "phone_e164"}
    }
    return {
        "status": payload.status,
        "summary": payload.summary,
        "conversation_duration": payload.conversation_duration,
        "total_cost": payload.total_cost,
        "user_data": user_data,
    }


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _first_http_url(value: Any) -> str | None:
    if isinstance(value, str):
        candidate = value.strip()
        if candidate.startswith(("http://", "https://")):
            return candidate
        return None
    if isinstance(value, dict):
        for key in ("recording_url", "recording", "url", "file_url"):
            found = _first_http_url(value.get(key))
            if found:
                return found
        return None
    if isinstance(value, (list, tuple)):
        for item in value:
            found = _first_http_url(item)
            if found:
                return found
    return None


def _recording_url(payload: BolnaWebhookPayload) -> str | None:
    """Find the hosted call recording in any of Bolna's payload shapes."""
    for source in (
        payload.recording_url,
        payload.recording_urls,
        payload.telephony_data,
        payload.call_data,
        payload.metadata,
    ):
        found = _first_http_url(source)
        if found:
            return found
    return None


def _extract_turns(raw: Any, default_language: Language) -> list[dict[str, Any]]:
    if not raw:
        return []
    turns: list[dict[str, Any]] = []
    if isinstance(raw, str):
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            speaker = "agent"
            if ":" in line:
                prefix, body = line.split(":", 1)
                if prefix.strip().lower() in {
                    "user",
                    "passenger",
                    "customer",
                    "caller",
                }:
                    speaker = "passenger"
                    line = body.strip()
                elif prefix.strip().lower() in {
                    "assistant",
                    "agent",
                    "ai",
                    "bot",
                    "priya",
                }:
                    line = body.strip()
            turns.append(
                {
                    "speaker": speaker,
                    "text": line,
                    "language": default_language,
                    "at_ms": len(turns) * 6000,
                }
            )
        return turns[:200]

    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                turns.append(
                    {
                        "speaker": "agent",
                        "text": item,
                        "language": default_language,
                        "at_ms": len(turns) * 6000,
                    }
                )
                continue
            if not isinstance(item, dict):
                continue
            role = str(item.get("role") or item.get("speaker") or "agent").lower()
            speaker = (
                "passenger"
                if role in {"user", "passenger", "customer", "caller"}
                else "agent"
            )
            text = item.get("content") or item.get("text") or item.get("message") or ""
            if not text:
                continue
            at_value = item.get("start_time") or item.get("start") or 0
            at_ms = _number(at_value)
            if at_ms is None:
                at_ms = len(turns) * 6000
            elif at_ms < 10_000:
                at_ms = at_ms * 1000
            turns.append(
                {
                    "speaker": speaker,
                    "text": str(text),
                    "language": default_language,
                    "at_ms": max(0, int(at_ms)),
                }
            )
    return turns[:200]


def _store_turns(
    db: Session, attempt: CallAttempt, payload: BolnaWebhookPayload
) -> None:
    if attempt.turns:
        return
    raw = payload.transcript or payload.conversation or payload.messages
    for index, turn in enumerate(_extract_turns(raw, attempt.language)):
        db.add(
            CallAttemptTurn(
                id=f"turn_{attempt.id}_{index + 1:02d}",
                call_attempt_id=attempt.id,
                sequence=index,
                speaker=turn["speaker"],
                text=turn["text"],
                language=turn["language"],
                at_ms=turn["at_ms"],
            )
        )


def _transcript_text(raw: Any) -> str | None:
    if isinstance(raw, str):
        return raw
    if isinstance(raw, list):
        parts = []
        for item in raw:
            if isinstance(item, dict):
                value = item.get("content") or item.get("text") or item.get("message")
                if value:
                    parts.append(str(value))
            elif isinstance(item, str):
                parts.append(item)
        return " ".join(parts) if parts else None
    return None


def _terminal_error(status: CallStatus) -> str | None:
    return {
        CallStatus.NO_ANSWER: "No answer.",
        CallStatus.FAILED: "Call failed before connecting.",
        CallStatus.DECLINED: "Passenger declined the call.",
    }.get(status)


def apply_live_webhook(
    db: Session, payload: BolnaWebhookPayload, raw: bytes
) -> dict[str, Any]:
    """Route one Bolna webhook to a clean-schema call attempt."""
    status = normalize_status(payload.status)
    execution_id = _execution_id(payload)
    attempt = _find_attempt(db, payload, execution_id)

    if attempt is None:
        event_key = (
            f"bolna_attempt:unmatched:{execution_id or 'unknown'}:{status.value}:"
            f"{hashlib.sha256(raw).hexdigest()[:12]}"
        )
        _add_event(db, event_key, payload.status, raw)
        stored = store_webhook_payload(
            db,
            event_key=event_key,
            call_attempt_id=None,
            status=status.value,
            raw=raw,
        )
        db.commit()
        return {
            "matched": False,
            "event_key": event_key,
            "payload_stored": stored is not None,
        }

    event_key = f"bolna_attempt:{attempt.id}:{status.value}"
    # The recording link can arrive on a later webhook than the transcript, so
    # persist it before the duplicate guard.
    recording_url = _recording_url(payload)
    if recording_url:
        attempt.recording_url = recording_url
    if db.scalar(select(WebhookEvent.id).where(WebhookEvent.event_key == event_key)):
        db.commit()
        return {
            "matched": True,
            "duplicate": True,
            "event_key": event_key,
            "call_attempt_id": attempt.id,
            "payload_stored": None,
        }

    _add_event(db, event_key, payload.status, raw)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        return {
            "matched": True,
            "duplicate": True,
            "event_key": event_key,
            "call_attempt_id": attempt.id,
            "payload_stored": None,
        }

    stored = store_webhook_payload(
        db,
        event_key=event_key,
        call_attempt_id=attempt.id,
        status=status.value,
        raw=raw,
    )
    if attempt.provider_call_id is None and execution_id:
        attempt.provider_call_id = execution_id
    attempt.provider_data = _provider_data(payload)

    if status in PENDING_CALL_STATUSES:
        if attempt.status not in TERMINAL_CALL_STATUSES:
            attempt.status = status
        db.commit()
        return {
            "matched": True,
            "call_attempt_id": attempt.id,
            "status": attempt.status.value,
            "event_key": event_key,
            "payload_stored": stored is not None,
        }

    if attempt.status in TERMINAL_CALL_STATUSES:
        db.commit()
        return {
            "matched": True,
            "ignored": True,
            "reason": "A terminal call state cannot move backwards.",
            "call_attempt_id": attempt.id,
            "status": attempt.status.value,
            "event_key": event_key,
            "payload_stored": stored is not None,
        }

    post_call: dict[str, Any] = {"applied": False}
    if status == CallStatus.COMPLETED:
        _store_turns(db, attempt, payload)
        post_call = apply_post_call_extraction(db, attempt, payload.extracted_data)
        if not post_call.get("applied"):
            post_call = apply_post_call_transcript_fallback(
                db,
                attempt,
                summary=payload.summary,
                transcript=_transcript_text(
                    payload.transcript or payload.conversation or payload.messages
                ),
            )
        if post_call.get("applied"):
            attempt.provider_data = {
                **(attempt.provider_data or {}),
                "post_call": post_call,
            }
        if payload.summary:
            attempt.summary = payload.summary

    duration = _number(payload.conversation_duration)
    # Bolna reports total_cost in US cents; store dollars so every reader agrees.
    cost_cents = _number(payload.total_cost)
    result = CallResult(
        status=status,
        provider_call_id=execution_id,
        error=_terminal_error(status),
        duration_seconds=max(0, int(duration or 0)),
        summary=payload.summary,
        cost_amount=max(0.0, (cost_cents or 0.0) / 100.0),
        cost_currency="USD",
    )
    outcome = finalize_live_attempt(db, attempt.id, result, commit=False)
    db.commit()
    return {
        "matched": True,
        "call_attempt_id": attempt.id,
        "status": outcome.call_status.value,
        "job_status": outcome.job_status.value,
        "retry_scheduled": outcome.retry_scheduled,
        "event_key": event_key,
        "payload_stored": stored is not None,
        "post_call": post_call,
    }
