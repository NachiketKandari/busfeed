from __future__ import annotations

import re
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AgentEvent, Call, CallTurn, Complaint, Feedback, Journey, Passenger
from ..schemas import BolnaWebhookPayload
from ..timeutils import utcnow


class BolnaError(RuntimeError):
    pass


def bolna_payload(journey: Journey, passenger: Passenger, call: Call, phone_number: str) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "agent_id": settings.bolna_agent_id,
        "recipient_phone_number": phone_number,
        "user_data": {
            "call_id": call.id,
            "journey_id": journey.id,
            "passenger_name": passenger.name.split()[0],
            "company_name": "Sahyadri Roadways",
            "route": journey.route,
            "delay_minutes": journey.delay_minutes,
            "language": call.language,
        },
    }
    if settings.bolna_from_number:
        payload["from_phone_number"] = settings.bolna_from_number
    return payload


def place_live_call(
    db: Session,
    *,
    journey: Journey,
    passenger: Passenger,
    phone_number: str,
    language: str,
) -> Call:
    if not settings.bolna_api_key or not settings.bolna_agent_id:
        raise BolnaError("Bolna is not configured. Set BOLNA_API_KEY and BOLNA_AGENT_ID.")

    call = Call(
        id=f"call_live_{utcnow().strftime('%Y%m%d%H%M%S%f')}",
        journey_id=journey.id,
        passenger_id=passenger.id,
        campaign_id="cmpg_post_journey",
        mode="live",
        provider="bolna",
        status="queued",
        language=language,
        recipient_phone=phone_number,
        is_test=True,
        started_at=utcnow(),
        summary="Live Bolna test call.",
    )
    db.add(call)
    db.flush()

    payload = bolna_payload(journey, passenger, call, phone_number)
    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{settings.bolna_api_base_url.rstrip('/')}/call",
                headers={
                    "Authorization": f"Bearer {settings.bolna_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
        if response.status_code >= 400:
            raise BolnaError(f"Bolna returned {response.status_code}: {response.text[:500]}")
        data = response.json()
        call.provider_call_id = data.get("execution_id")
        call.status = "queued"
        call.provider_data = {"request": payload, "response": data}
        call.error_message = None
        db.commit()
        db.refresh(call)
        return call
    except Exception as exc:
        call.status = "failed"
        call.error_message = str(exc)[:1000]
        call.ended_at = utcnow()
        call.provider_data = {"request": payload}
        db.commit()
        if isinstance(exc, BolnaError):
            raise
        raise BolnaError(f"Could not reach Bolna: {exc}") from exc


def normalize_status(status: str | None) -> str:
    value = (status or "").lower().replace("_", "-")
    return {
        "queued": "queued",
        "initiated": "ringing",
        "ringing": "ringing",
        "in-progress": "in_progress",
        "inprogress": "in_progress",
        "call-disconnected": "in_progress",
        "completed": "completed",
        "no-answer": "no_answer",
        "noanswer": "no_answer",
        "busy": "no_answer",
        "declined": "declined",
        "failed": "failed",
        "error": "failed",
        "canceled": "failed",
        "cancelled": "failed",
    }.get(value, value or "failed")


def _extract_transcript(payload: dict[str, Any], call: Call) -> list[dict[str, Any]]:
    raw = payload.get("transcript") or payload.get("conversation") or payload.get("messages")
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
                if prefix.strip().lower() in {"user", "passenger", "customer", "caller"}:
                    speaker = "passenger"
                    line = body.strip()
                elif prefix.strip().lower() in {"assistant", "agent", "ai", "bot", "priya"}:
                    line = body.strip()
            turns.append({"speaker": speaker, "text": line, "language": call.language, "at_ms": len(turns) * 6000})
        return turns

    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                turns.append({"speaker": "agent", "text": item, "language": call.language, "at_ms": len(turns) * 6000})
                continue
            if not isinstance(item, dict):
                continue
            role = str(item.get("role") or item.get("speaker") or "agent").lower()
            speaker = "passenger" if role in {"user", "passenger", "customer", "caller"} else "agent"
            text = item.get("content") or item.get("text") or item.get("message") or ""
            at_value = item.get("start_time") or item.get("start") or 0
            try:
                at_ms = int(float(at_value) * 1000) if float(at_value) < 10000 else int(float(at_value))
            except (TypeError, ValueError):
                at_ms = len(turns) * 6000
            if text:
                turns.append(
                    {
                        "speaker": speaker,
                        "text": str(text),
                        "language": str(item.get("language") or call.language),
                        "at_ms": at_ms,
                    }
                )
    return turns[:200]


def _nested_value(data: Any, keys: set[str]) -> Any:
    if isinstance(data, dict):
        for key, value in data.items():
            if key.lower() in keys:
                return value
        for value in data.values():
            found = _nested_value(value, keys)
            if found is not None:
                return found
    elif isinstance(data, list):
        for value in data:
            found = _nested_value(value, keys)
            if found is not None:
                return found
    return None


def _rating(value: Any) -> int | None:
    try:
        number = int(float(str(value).strip().split()[0]))
    except (TypeError, ValueError, IndexError):
        return None
    return number if 1 <= number <= 5 else None


def _extract_feedback(db: Session, call: Call, payload: BolnaWebhookPayload) -> Feedback | None:
    existing = db.scalar(select(Feedback).where(Feedback.call_id == call.id))
    if existing:
        return existing
    data = payload.extracted_data or {}
    overall = _rating(_nested_value(data, {"overall_rating", "overall", "rating"}))
    if overall is None:
        return None
    field_aliases = {
        "cleanliness_rating": {"cleanliness_rating", "cleanliness"},
        "safety_rating": {"safety_rating", "safety"},
        "punctuality_rating": {"punctuality_rating", "punctuality"},
        "bus_condition_rating": {"bus_condition_rating", "bus_condition"},
        "stops_rating": {"stops_rating", "stops"},
        "staff_rating": {"staff_rating", "staff", "staff_behaviour", "staff_behavior"},
    }
    values = {"overall_rating": overall}
    for field, aliases in field_aliases.items():
        values[field] = _rating(_nested_value(data, aliases))
    suggestion = _nested_value(data, {"suggestion", "comment", "feedback", "notes"})
    feedback = Feedback(
        id=f"fb_{call.id}",
        call_id=call.id,
        would_recommend=overall >= 4,
        suggestion=str(suggestion)[:2000] if suggestion else None,
        **values,
    )
    db.add(feedback)

    complaint_value = _nested_value(data, {"complaint", "complaint_category", "issue"})
    category = None
    description = None
    if isinstance(complaint_value, dict):
        category = complaint_value.get("category") or complaint_value.get("type")
        description = complaint_value.get("description") or complaint_value.get("details")
    elif isinstance(complaint_value, str):
        category = complaint_value
    if category or overall <= 2:
        category = category or "staff"
        description = description or str(_nested_value(data, {"complaint_description", "issue_description"}) or "Low rating reported.")
        if not db.scalar(select(Complaint).where(Complaint.call_id == call.id)):
            db.add(
                Complaint(
                    id=f"compl_{call.id}",
                    call_id=call.id,
                    category=str(category)[:40],
                    severity="high" if str(category) in {"safety", "staff"} else "medium",
                    description=str(description)[:2000],
                    follow_up_requested=bool(_nested_value(data, {"follow_up_requested", "callback_requested"})),
                    status="open",
                )
            )
    call.sentiment = "positive" if overall >= 4 else ("neutral" if overall == 3 else "negative")
    if not db.scalar(
        select(AgentEvent).where(AgentEvent.call_id == call.id, AgentEvent.tool == "record_feedback")
    ):
        db.add(
            AgentEvent(
                call_id=call.id,
                tool="record_feedback",
                request={"source": "bolna_webhook"},
                response={"saved": True, "overall_rating": overall},
                latency_ms=0,
            )
        )
    return feedback


def _derive_fallback_feedback(db: Session, call: Call, payload_data: dict) -> Feedback | None:
    """Best-effort extraction when the LLM forgets to call record_feedback.

    Bolna's call summary and transcript are still structured evidence. This
    fallback keeps the operator dashboard useful instead of showing a completed
    call with no feedback.
    """
    existing = db.scalar(select(Feedback).where(Feedback.call_id == call.id))
    if existing:
        return existing

    summary = str(payload_data.get("summary") or call.summary or "")
    transcript = payload_data.get("transcript") or payload_data.get("conversation") or ""
    text = f"{summary} {' '.join(str(item) for item in transcript)}" if isinstance(transcript, list) else f"{summary} {transcript}"
    overall = None
    match = re.search(r"(?<!\d)([1-5])\s*(?:out of|/)\s*5", summary, re.I)
    if not match:
        match = re.search(r"(?<!\d)([1-5])\s*(?:out of|/)\s*5", text, re.I)
    if match:
        overall = int(match.group(1))
    if overall is None:
        match = re.search(r"(?:rated|rating|score)[^0-9]{0,24}([1-5])", summary, re.I)
        if match:
            overall = int(match.group(1))
    if overall is None:
        return None

    lowered = text.lower()
    complaint_category = None
    complaint_description = None
    if re.search(r"\b(delay|late|देरी|उशीर)\b", lowered):
        complaint_category = "punctuality"
        sentences = re.split(r"(?<=[.!?])\s+", summary)
        complaint_description = next(
            (sentence for sentence in sentences if re.search(r"delay|late|देरी|उशीर", sentence, re.I)),
            "Passenger reported a delay.",
        )
    elif "refund" in lowered:
        complaint_category = "staff"
        complaint_description = "Passenger requested a refund or support follow-up."

    follow_up = bool(re.search(r"refund|callback|support|call me|सहायता|रिफंड", lowered))
    values = {
        "overall_rating": overall,
        "cleanliness_rating": None,
        "safety_rating": None,
        "punctuality_rating": 2 if "punctuality" == complaint_category else None,
        "bus_condition_rating": 4 if "bus condition" in lowered and re.search(r"acceptable|okay|good|ठीक", lowered) else None,
        "stops_rating": None,
        "staff_rating": 4 if "staff" in lowered and re.search(r"acceptable|okay|good|ठीक", lowered) else None,
    }
    feedback = Feedback(
        id=f"fb_{call.id}",
        call_id=call.id,
        would_recommend=overall >= 4,
        suggestion=(complaint_description or summary)[:2000] if (complaint_description or summary) else None,
        **values,
    )
    db.add(feedback)
    if complaint_category:
        if not db.scalar(select(Complaint).where(Complaint.call_id == call.id)):
            db.add(
                Complaint(
                    id=f"compl_{call.id}",
                    call_id=call.id,
                    category=complaint_category,
                    severity="medium",
                    description=str(complaint_description)[:2000],
                    follow_up_requested=follow_up,
                    status="open",
                )
            )
    call.sentiment = "positive" if overall >= 4 else ("neutral" if overall == 3 else "negative")
    if not db.scalar(
        select(AgentEvent).where(AgentEvent.call_id == call.id, AgentEvent.tool == "record_feedback")
    ):
        db.add(
            AgentEvent(
                call_id=call.id,
                tool="record_feedback",
                request={"source": "webhook_fallback"},
                response={"saved": True, "overall_rating": overall},
                latency_ms=0,
            )
        )
    if complaint_category and not db.scalar(
        select(AgentEvent).where(AgentEvent.call_id == call.id, AgentEvent.tool == "flag_complaint")
    ):
        db.add(
            AgentEvent(
                call_id=call.id,
                tool="flag_complaint",
                request={"source": "webhook_fallback", "category": complaint_category},
                response={"saved": True, "follow_up_requested": follow_up},
                latency_ms=0,
            )
        )
    return feedback


def apply_webhook(db: Session, call: Call, payload: BolnaWebhookPayload) -> dict[str, Any]:
    status = normalize_status(payload.status)
    call.status = status
    if payload.summary:
        call.summary = payload.summary
    if payload.recording_url:
        call.recording_url = payload.recording_url
    if payload.conversation_duration is not None:
        call.duration_seconds = int(payload.conversation_duration)
    if payload.total_cost is not None:
        # Bolna reports total_cost in US cents.
        call.cost_amount = float(payload.total_cost) / 100.0
        call.cost_currency = "USD"

    feedback = None
    if status == "completed":
        call.ended_at = call.ended_at or utcnow()
        if not call.turns:
            turns = _extract_transcript(payload.model_dump(exclude_none=True), call)
            for index, turn in enumerate(turns):
                db.add(
                    CallTurn(
                        id=f"turn_{call.id}_wh_{index + 1:02d}",
                        call_id=call.id,
                        sequence=index,
                        speaker=turn["speaker"],
                        text=turn["text"],
                        language=turn["language"],
                        at_ms=turn["at_ms"],
                    )
                )
        feedback = _extract_feedback(db, call, payload)
        if not feedback:
            feedback = _derive_fallback_feedback(db, call, payload.model_dump(exclude_none=True))
        if feedback:
            call.summary = call.summary or "Call completed and structured feedback was extracted."
        elif not call.summary:
            call.summary = "Call completed. No structured feedback was extracted."
    elif status in {"no_answer", "failed", "declined"} and not call.summary:
        call.summary = {
            "no_answer": "No answer.",
            "failed": "Call failed before connecting.",
            "declined": "Passenger declined the call.",
        }[status]

    call.provider_data = payload.model_dump(exclude_none=True)
    db.commit()
    return {"call_id": call.id, "status": call.status, "has_feedback": bool(feedback)}
