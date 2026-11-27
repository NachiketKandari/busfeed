from __future__ import annotations

import json

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Call, Feedback, Journey


def _make_queued_call(
    *,
    call_id: str = "call_webhook_test",
    execution_id: str = "exec_test_1",
    journey_id: str = "jny_2002",
) -> str:
    with SessionLocal() as db:
        journey = db.scalar(select(Journey).where(Journey.id == journey_id))
        assert journey is not None
        call = Call(
            id=call_id,
            journey_id=journey.id,
            passenger_id=journey.passenger_id,
            campaign_id="cmpg_post_journey",
            mode="live",
            provider="bolna",
            provider_call_id=execution_id,
            status="queued",
            language="en",
            recipient_phone="+919999999999",
            is_test=True,
        )
        db.add(call)
        db.commit()
    return call_id


def test_webhook_is_validated_and_idempotent(client):
    call_id = _make_queued_call()
    payload = {
        "id": "exec_test_1",
        "status": "completed",
        "summary": "Live test call completed.",
        "conversation_duration": 101,
        "recording_url": "https://example.invalid/recording.mp3",
        "transcript": [
            {"role": "assistant", "content": "Hi, this is Priya."},
            {"role": "user", "content": "The journey was good."},
        ],
        "extracted_data": {
            "overall_rating": 4,
            "cleanliness_rating": 5,
            "safety_rating": 5,
            "punctuality_rating": 3,
            "bus_condition_rating": 4,
            "stops_rating": 4,
            "staff_rating": 5,
        },
    }

    first = client.post("/api/webhooks/bolna", content=json.dumps(payload), headers={"content-type": "application/json"})
    assert first.status_code == 200, first.text
    assert first.json()["matched"] is True
    assert first.json()["status"] == "completed"

    second = client.post(
        "/api/webhooks/bolna",
        content=json.dumps(payload),
        headers={"content-type": "application/json"},
    )
    assert second.status_code == 200
    assert second.json()["duplicate"] is True

    detail = client.get(f"/api/calls/{call_id}").json()
    assert detail["status"] == "completed"
    assert detail["feedback"]["overall_rating"] == 4
    assert detail["recording_url"] == "https://example.invalid/recording.mp3"
    assert len(detail["turns"]) == 2

    with SessionLocal() as db:
        feedback_count = len(db.scalars(select(Feedback).where(Feedback.call_id == call_id)).all())
        assert feedback_count == 1


def test_webhook_rejects_invalid_payload(client):
    response = client.post(
        "/api/webhooks/bolna",
        json={"not": "a valid event"},
    )
    assert response.status_code == 422


def test_completed_call_without_extraction_uses_summary_fallback(client):
    call_id = _make_queued_call(
        call_id="call_webhook_fallback",
        execution_id="exec_test_fallback",
        journey_id="jny_2003",
    )
    payload = {
        "id": "exec_test_fallback",
        "status": "completed",
        "summary": (
            "The passenger rated the journey 3 out of 5 and reported a 25-minute delay. "
            "They asked for a refund and the assistant offered a support follow-up."
        ),
        "transcript": [
            {"role": "assistant", "content": "How was your journey?"},
            {"role": "user", "content": "The bus was 25 minutes late and I want a refund."},
        ],
        "conversation_duration": 118,
    }
    response = client.post("/api/webhooks/bolna", json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["has_feedback"] is True

    detail = client.get(f"/api/calls/{call_id}").json()
    assert detail["feedback"]["overall_rating"] == 3
    assert detail["complaint"]["category"] == "punctuality"
    assert detail["complaint"]["follow_up_requested"] is True
    assert {event["tool"] for event in detail["tool_events"]} >= {"record_feedback", "flag_complaint"}
