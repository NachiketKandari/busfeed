from __future__ import annotations

from .models import Call, Campaign, Company, Complaint, Journey, Passenger, Question
from .timeutils import format_duration, iso_utc, mask_phone

STATUS_LABELS = {
    "queued": "Queued",
    "ringing": "Ringing",
    "in_progress": "In progress",
    "completed": "Completed",
    "no_answer": "No answer",
    "declined": "Declined",
    "failed": "Failed",
    "opted_out": "Opted out",
}

LANGUAGE_LABELS = {"en": "English", "hi": "Hindi", "mr": "Marathi"}
CONSENT_LABELS = {"granted": "Consent on file", "pending": "Consent pending", "opted_out": "Opted out"}
CATEGORY_LABELS = {
    "overall": "Overall",
    "cleanliness": "Cleanliness",
    "safety": "Safety",
    "punctuality": "Punctuality",
    "bus_condition": "Bus condition",
    "stops": "Boarding & stops",
    "staff": "Staff behaviour",
}
COMPLAINT_CATEGORY_LABELS = {
    "punctuality": "Punctuality",
    "cleanliness": "Cleanliness",
    "safety": "Safety",
    "staff": "Staff behaviour",
    "stops": "Boarding & stops",
    "bus_condition": "Bus condition",
}
SEVERITY_LABELS = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Critical"}


def initials(name: str) -> str:
    parts = [part for part in name.split() if part]
    return "".join(part[0] for part in parts[:2]).upper() or "?"


def serialize_company(company: Company | None) -> dict | None:
    if not company:
        return None
    return {
        "id": company.id,
        "name": company.name,
        "short_name": company.short_name,
        "support_phone": company.support_phone,
        "support_phone_masked": mask_phone(company.support_phone),
        "timezone": company.timezone,
        "brand_color": company.brand_color,
    }


def serialize_passenger_min(passenger: Passenger) -> dict:
    return {
        "id": passenger.id,
        "name": passenger.name,
        "initials": initials(passenger.name),
        "phone_masked": mask_phone(passenger.phone_e164),
        "preferred_language": passenger.preferred_language,
        "preferred_language_label": LANGUAGE_LABELS.get(passenger.preferred_language, passenger.preferred_language),
        "consent_status": passenger.consent_status,
        "consent_label": CONSENT_LABELS.get(passenger.consent_status, passenger.consent_status),
    }


def serialize_journey(journey: Journey) -> dict:
    calls = sorted(journey.calls, key=lambda item: item.started_at or item.created_at, reverse=True)
    last_call = calls[0] if calls else None
    return {
        "id": journey.id,
        "route": journey.route,
        "origin": journey.origin,
        "destination": journey.destination,
        "service_name": journey.service_name,
        "bus_number": journey.bus_number,
        "seat": journey.seat,
        "scheduled_departure": iso_utc(journey.scheduled_departure),
        "actual_departure": iso_utc(journey.actual_departure),
        "completed_at": iso_utc(journey.completed_at),
        "delay_minutes": journey.delay_minutes,
        "status": journey.status,
        "passenger": serialize_passenger_min(journey.passenger),
        "eligible": journey.status == "completed" and journey.passenger.consent_status == "granted",
        "call_count": len(calls),
        "last_call": serialize_call_summary(last_call) if last_call else None,
    }


def serialize_feedback(feedback) -> dict | None:  # type: ignore[no-untyped-def]
    if not feedback:
        return None
    categories = [
        {"key": key, "label": CATEGORY_LABELS[key], "rating": getattr(feedback, f"{key}_rating")}
        for key in ["cleanliness", "safety", "punctuality", "bus_condition", "stops", "staff"]
    ]
    return {
        "overall_rating": feedback.overall_rating,
        "categories": categories,
        "would_recommend": feedback.would_recommend,
        "suggestion": feedback.suggestion,
    }


def serialize_complaint(complaint: Complaint | None) -> dict | None:
    if not complaint:
        return None
    call = complaint.call
    return {
        "id": complaint.id,
        "call_id": complaint.call_id,
        "category": complaint.category,
        "category_label": COMPLAINT_CATEGORY_LABELS.get(complaint.category, complaint.category),
        "severity": complaint.severity,
        "severity_label": SEVERITY_LABELS.get(complaint.severity, complaint.severity),
        "description": complaint.description,
        "follow_up_requested": complaint.follow_up_requested,
        "status": complaint.status,
        "created_at": iso_utc(complaint.created_at),
        "resolved_at": iso_utc(complaint.resolved_at),
        "passenger_name": call.passenger.name if call and call.passenger else "Passenger",
        "route": call.journey.route if call and call.journey else "",
        "rating": call.feedback.overall_rating if call and call.feedback else None,
    }


def serialize_call_summary(call: Call | None) -> dict | None:
    if not call:
        return None
    rating = call.feedback.overall_rating if call.feedback else None
    return {
        "id": call.id,
        "status": call.status,
        "status_label": STATUS_LABELS.get(call.status, call.status.title()),
        "mode": call.mode,
        "provider": call.provider,
        "is_test": call.is_test,
        "language": call.language,
        "language_label": LANGUAGE_LABELS.get(call.language, call.language),
        "passenger": serialize_passenger_min(call.passenger) if call.passenger else None,
        "journey": {
            "id": call.journey.id,
            "route": call.journey.route,
            "service_name": call.journey.service_name,
            "completed_at": iso_utc(call.journey.completed_at),
            "delay_minutes": call.journey.delay_minutes,
        }
        if call.journey
        else None,
        "rating": rating,
        "duration_seconds": call.duration_seconds,
        "duration_label": format_duration(call.duration_seconds),
        "started_at": iso_utc(call.started_at or call.created_at),
        "ended_at": iso_utc(call.ended_at),
        "summary": call.summary,
        "sentiment": call.sentiment,
        "has_complaint": bool(call.complaint),
        "complaint_status": call.complaint.status if call.complaint else None,
    }


def serialize_call_detail(call: Call) -> dict:
    base = serialize_call_summary(call) or {}
    base.update(
        {
            "recipient_phone_masked": mask_phone(call.recipient_phone),
            "provider_call_id": call.provider_call_id,
            "recording_url": call.recording_url,
            "cost_amount": call.cost_amount,
            "cost_currency": call.cost_currency,
            "error_message": call.error_message,
            "feedback": serialize_feedback(call.feedback),
            "complaint": serialize_complaint(call.complaint),
            "turns": [
                {
                    "id": turn.id,
                    "sequence": turn.sequence,
                    "speaker": turn.speaker,
                    "text": turn.text,
                    "language": turn.language,
                    "language_label": LANGUAGE_LABELS.get(turn.language, turn.language),
                    "at_ms": turn.at_ms,
                }
                for turn in call.turns
            ],
            "tool_events": [
                {
                    "id": event.id,
                    "tool": event.tool,
                    "label": event.tool.replace("_", " ").title(),
                    "latency_ms": event.latency_ms,
                    "created_at": iso_utc(event.created_at),
                    "request": event.request,
                    "response": event.response,
                }
                for event in call.events
            ],
        }
    )
    return base


def serialize_campaign(campaign: Campaign) -> dict:
    return {
        "id": campaign.id,
        "name": campaign.name,
        "status": campaign.status,
        "call_window_start": campaign.call_window_start,
        "call_window_end": campaign.call_window_end,
        "max_attempts": campaign.max_attempts,
        "retry_delay_minutes": campaign.retry_delay_minutes,
        "daily_cap": campaign.daily_cap,
        "languages": campaign.languages,
        "language_labels": [LANGUAGE_LABELS.get(lang, lang) for lang in campaign.languages],
        "updated_at": iso_utc(campaign.updated_at),
    }


def serialize_question(question: Question) -> dict:
    return {
        "id": question.id,
        "key": question.key,
        "label_en": question.label_en,
        "label_hi": question.label_hi,
        "label_mr": question.label_mr,
        "enabled": question.enabled,
        "sort_order": question.sort_order,
    }
