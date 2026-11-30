from __future__ import annotations

from app.db import SessionLocal
from app.models import Passenger


def test_health_and_overview(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["db_ok"] is True
    assert health.json()["schema_revision"]

    response = client.get("/api/overview")
    assert response.status_code == 200
    data = response.json()
    assert data["company"]["name"] == "Sahyadri Roadways"
    assert data["stats"]["calls_attempted"] == 42
    assert data["stats"]["calls_completed"] == 22
    assert len(data["trend"]) == 14
    assert len(data["recent_conversations"]) > 0


def test_calls_journeys_passengers_and_settings(client):
    calls = client.get("/api/calls")
    assert calls.status_code == 200
    assert calls.json()["total"] == 42

    journeys = client.get("/api/journeys")
    assert journeys.status_code == 200
    assert journeys.json()["summary"]["total"] == 60

    passengers = client.get("/api/passengers")
    assert passengers.status_code == 200
    assert passengers.json()["summary"]["total"] == 36

    campaign = client.get("/api/campaign")
    assert campaign.status_code == 200
    assert len(campaign.json()["questions"]) == 7

    integration = client.get("/api/integrations/status")
    assert integration.status_code == 200
    assert integration.json()["simulator"]["ready"] is True


def test_simulator_creates_structured_feedback(client):
    start = client.post(
        "/api/simulator/sessions",
        json={"journey_id": "jny_2060", "language": "hi"},
    )
    assert start.status_code == 200
    session = start.json()
    assert session["state"] == "consent"
    assert session["messages"][0]["speaker"] == "agent"
    call_id = session["call_id"]

    for text in ["हाँ, बोलिए", "4", "3", "5", "2", "4", "4", "4"]:
        turn = client.post(
            f"/api/simulator/sessions/{call_id}/turns",
            json={"text": text, "language": "hi"},
        )
        assert turn.status_code == 200, turn.text

    complaint = client.post(
        f"/api/simulator/sessions/{call_id}/turns",
        json={"text": "Bus 25 minutes late थी और किसी ने update नहीं दिया", "language": "hi"},
    )
    assert complaint.status_code == 200
    assert complaint.json()["state"] == "callback"

    callback = client.post(
        f"/api/simulator/sessions/{call_id}/turns",
        json={"text": "हाँ, call कीजिए", "language": "hi"},
    )
    assert callback.status_code == 200
    assert callback.json()["state"] == "extra"

    faq = client.post(
        f"/api/simulator/sessions/{call_id}/turns",
        json={"text": "Refund policy", "language": "hi"},
    )
    assert faq.status_code == 200
    assert any("refund" in message["text"].lower() for message in faq.json()["messages"])

    done = client.post(
        f"/api/simulator/sessions/{call_id}/turns",
        json={"text": "Bas इतना ही", "language": "hi"},
    )
    assert done.status_code == 200
    assert done.json()["state"] == "confirm"

    finish = client.post(
        f"/api/simulator/sessions/{call_id}/turns",
        json={"text": "हाँ, सही है", "language": "hi"},
    )
    assert finish.status_code == 200
    assert finish.json()["done"] is True
    assert finish.json()["summary"]

    detail = client.get(f"/api/calls/{call_id}")
    assert detail.status_code == 200
    record = detail.json()
    assert record["status"] == "completed"
    assert record["feedback"]["overall_rating"] == 4
    assert record["complaint"]["category"] == "punctuality"
    assert record["complaint"]["follow_up_requested"] is True
    assert len(record["turns"]) >= 15
    assert {event["tool"] for event in record["tool_events"]} >= {"get_journey_context", "record_feedback", "flag_complaint"}


def test_marathi_simulator_uses_natural_quick_replies(client):
    start = client.post(
        "/api/simulator/sessions",
        json={"journey_id": "jny_2059", "language": "mr"},
    )
    assert start.status_code == 200
    session = start.json()
    assert "हो, बोला" in session["quick_replies"]
    call_id = session["call_id"]

    for text in ["हो, बोला", "4", "5", "4", "5", "4", "5", "4", "Etkech"]:
        turn = client.post(
            f"/api/simulator/sessions/{call_id}/turns",
            json={"text": text, "language": "mr"},
        )
        assert turn.status_code == 200, turn.text
    assert turn.json()["state"] == "confirm"

    finish = client.post(
        f"/api/simulator/sessions/{call_id}/turns",
        json={"text": "हो, बरोबर आहे", "language": "mr"},
    )
    assert finish.status_code == 200
    assert finish.json()["done"] is True

    record = client.get(f"/api/calls/{call_id}").json()
    assert record["feedback"]["overall_rating"] == 4
    assert record["complaint"] is None


def test_opt_out_is_recorded(client):
    start = client.post(
        "/api/simulator/sessions",
        json={"journey_id": "jny_2059", "language": "en"},
    )
    assert start.status_code == 200
    call_id = start.json()["call_id"]
    response = client.post(
        f"/api/simulator/sessions/{call_id}/turns",
        json={"text": "Stop calling me", "language": "en"},
    )
    assert response.status_code == 200
    assert response.json()["done"] is True

    detail = client.get(f"/api/calls/{call_id}").json()
    assert detail["status"] == "declined"
    passenger_id = detail["passenger"]["id"]
    with SessionLocal() as db:
        passenger = db.get(Passenger, passenger_id)
        assert passenger is not None
        assert passenger.opted_out_at is not None
