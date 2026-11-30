from __future__ import annotations

import pytest
from ops_dataset import DEMO_TRIP_ID, seed_ops_demo
from sqlalchemy import func, select
from support import make_seed_riders_callable

from app.db import SessionLocal
from app.domain.enums import IssueStatus
from app.domain.models import Alert, CallControl, CallFeedback, CallJob, Issue, Trip
from app.domain.seed import TRIP_ID, seed_clean_subset


def _reset_demo() -> None:
    with SessionLocal() as db:
        seed_clean_subset(db, reset=True)
        make_seed_riders_callable(db)
        seed_ops_demo(db)
        control = db.get(CallControl, "default")
        assert control is not None
        control.calls_paused = False
        control.paused_reason = None
        control.paused_at = None
        db.commit()


@pytest.fixture()
def ops_client(client, monkeypatch):
    _reset_demo()
    return client


def _home(client) -> dict:
    response = client.get("/api/ops/home")
    assert response.status_code == 200, response.text
    return response.json()


def _feedback(client) -> list[dict]:
    response = client.get("/api/feedback")
    assert response.status_code == 200, response.text
    return response.json()


def _issues(client) -> list[dict]:
    response = client.get("/api/issues")
    assert response.status_code == 200, response.text
    return response.json()


def _trips(client) -> list[dict]:
    response = client.get("/api/trips")
    assert response.status_code == 200, response.text
    return response.json()


def test_ops_home_surfaces_urgent_alerts_and_attention(ops_client):
    home = _home(ops_client)

    assert home["calls_paused"] is False
    assert home["stats"] == {
        "open_urgent_alerts": 2,
        "open_issues": 4,
        "calls_completed_today": 6,
        "feedback_today": 6,
        "avg_rating_today": 2.8,
        "trips_today": 2,
    }
    assert {alert["type"] for alert in home["urgent_alerts"]} == {
        "stop_mismatch",
        "safety",
    }
    assert all(alert["severity"] == "urgent" for alert in home["urgent_alerts"])
    mismatch = next(
        alert for alert in home["urgent_alerts"] if alert["type"] == "stop_mismatch"
    )
    assert mismatch["still_onboard"] is True
    assert mismatch["passenger_name"] == "Meera Joshi"

    assert len(home["attention_issues"]) == 4
    assert {issue["severity"] for issue in home["attention_issues"]} == {
        "critical",
        "high",
        "medium",
    }
    assert len(home["recent_feedback"]) == 6
    assert len(home["today_trips"]) == 2
    assert {trip["status"] for trip in home["today_trips"]} == {
        "in_progress",
        "completed",
    }


def test_feedback_filters_detail_and_masked_phone(ops_client):
    rows = _feedback(ops_client)
    assert len(rows) == 6
    assert all(row["passenger_phone_masked"].startswith("••••") for row in rows)
    assert all("+91" not in row["passenger_phone_masked"] for row in rows)

    worst = ops_client.get("/api/feedback?rating=1")
    assert worst.status_code == 200
    assert len(worst.json()) == 1
    assert worst.json()[0]["passenger_name"] == "Meera Joshi"

    marathi = ops_client.get("/api/feedback?language=mr")
    assert marathi.status_code == 200
    assert len(marathi.json()) == 3

    with_issue = ops_client.get("/api/feedback?has_issue=true")
    assert with_issue.status_code == 200
    assert len(with_issue.json()) == 5
    without_issue = ops_client.get("/api/feedback?has_issue=false")
    assert without_issue.status_code == 200
    assert len(without_issue.json()) == 1

    low = ops_client.get("/api/feedback?max_rating=3")
    assert low.status_code == 200
    assert len(low.json()) == 4
    assert all(row["overall_rating"] <= 3 for row in low.json())

    stop_id = rows[0]["stop_id"]
    by_stop = ops_client.get(f"/api/feedback?stop_id={stop_id}")
    assert by_stop.status_code == 200
    assert by_stop.json()
    assert all(row["stop_id"] == stop_id for row in by_stop.json())

    with_note = ops_client.get("/api/feedback?has_note=true")
    assert with_note.status_code == 200
    assert all(row["feedback_note"] for row in with_note.json())
    without_note = ops_client.get("/api/feedback?has_note=false")
    assert without_note.status_code == 200
    assert all(not row["feedback_note"] for row in without_note.json())

    search = ops_client.get("/api/feedback?q=Sara")
    assert search.status_code == 200
    assert [row["passenger_name"] for row in search.json()] == ["Sara Khan"]

    call_id = worst.json()[0]["call_id"]
    detail = ops_client.get(f"/api/feedback/{call_id}")
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["passenger_name"] == "Meera Joshi"
    assert body["overall_rating"] == 1
    assert body["stop_confirmed"] is False
    assert body["reported_stop_name"] == "Khandala"
    assert body["trip"]["id"] == DEMO_TRIP_ID
    assert body["stop"]["name"] == "Khandala"
    assert len(body["transcript"]) >= 4
    assert body["issue"]["category"] == "stop_boarding"
    assert [alert["type"] for alert in body["alerts"]] == ["stop_mismatch"]
    assert body["conductor"] == "Suresh Pawar"
    tool_names = {event["tool"] for event in body["tool_events"]}
    assert {"trip_context", "flag_stop_mismatch", "record_feedback"} <= tool_names

    missing = ops_client.get("/api/feedback/call_missing")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "not_found"


def test_issue_resolution_requires_owner_and_note(ops_client):
    rows = _issues(ops_client)
    assert len(rows) == 5
    assert {row["status"] for row in rows} == {"open", "in_review", "resolved"}

    resolved = ops_client.get("/api/issues?status=resolved")
    assert resolved.status_code == 200
    assert len(resolved.json()) == 1
    assert resolved.json()[0]["resolution_note"]

    safety = ops_client.get("/api/issues?category=safety")
    assert safety.status_code == 200
    assert len(safety.json()) == 1

    critical = ops_client.get("/api/issues?severity=critical")
    assert critical.status_code == 200
    assert len(critical.json()) == 2

    unassigned = ops_client.get("/api/issues?unassigned=true")
    assert unassigned.status_code == 200
    assert len(unassigned.json()) == 2
    assert all(row["owner_name"] is None for row in unassigned.json())

    mine = ops_client.get("/api/issues?owner=Ops%20Lead")
    assert mine.status_code == 200
    assert len(mine.json()) == 3

    search = ops_client.get("/api/issues?q=Khandala")
    assert search.status_code == 200
    assert [row["stop_name"] for row in search.json()] == ["Khandala"]

    target = next(row for row in rows if row["category"] == "punctuality")
    url = f"/api/issues/{target['id']}"

    missing_owner = ops_client.patch(
        url, json={"status": "resolved", "resolution_note": "Coach the driver."}
    )
    assert missing_owner.status_code == 409
    assert "owner" in missing_owner.json()["error"]["message"].lower()

    missing_note = ops_client.patch(
        url, json={"status": "resolved", "owner_name": "Ops Lead"}
    )
    assert missing_note.status_code == 409
    assert "action note" in missing_note.json()["error"]["message"].lower()

    fixed = ops_client.patch(
        url,
        json={
            "status": "resolved",
            "owner_name": "Ops Lead",
            "resolution_note": "Driver coached on the Talegaon delay and ETA updates.",
        },
    )
    assert fixed.status_code == 200, fixed.text
    issue = fixed.json()["issue"]
    assert issue["status"] == "resolved"
    assert issue["owner_name"] == "Ops Lead"
    assert (
        issue["resolution_note"]
        == "Driver coached on the Talegaon delay and ETA updates."
    )
    assert issue["resolved_at"] is not None
    assert any(note["kind"] == "resolution" for note in issue["notes"])

    reopened = ops_client.patch(url, json={"status": "open"})
    assert reopened.status_code == 200, reopened.text
    reopened_issue = reopened.json()["issue"]
    assert reopened_issue["status"] == "open"
    assert reopened_issue["resolved_at"] is None
    assert any("reopened" in note["note"].lower() for note in reopened_issue["notes"])

    missing = ops_client.patch("/api/issues/iss_missing", json={"status": "open"})
    assert missing.status_code == 404


def test_trip_list_and_detail(ops_client):
    trips = _trips(ops_client)
    assert len(trips) == 2
    pilot = next(trip for trip in trips if trip["id"] == TRIP_ID)
    demo = next(trip for trip in trips if trip["id"] == DEMO_TRIP_ID)

    search = ops_client.get("/api/trips?q=Deccan")
    assert search.status_code == 200
    assert len(search.json()) == 2

    assert pilot["status"] == "in_progress"
    assert pilot["next_stop_name"] == "Wakad"
    assert pilot["manifest_total"] == 10
    assert pilot["calls_completed"] == 0
    assert pilot["open_alerts"] == 0

    assert demo["status"] == "completed"
    assert demo["stops_total"] == 9
    assert demo["stops_completed"] == 9
    assert demo["manifest_total"] == 10
    assert demo["calls_completed"] == 6
    assert demo["open_issues"] == 4
    assert demo["urgent_alerts"] == 2

    detail = ops_client.get(f"/api/trips/{DEMO_TRIP_ID}")
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert len(body["stops"]) == 9
    assert len(body["manifest"]) == 10
    assert len(body["calls"]) == 8
    assert len(body["issues"]) == 5
    assert len(body["alerts"]) == 3
    assert all(row["phone_masked"].startswith("••••") for row in body["manifest"])
    assert {call["status"] for call in body["calls"]} == {
        "completed",
        "no_answer",
        "failed",
    }
    assert all(
        attempt["status"] == "completed"
        for call in body["calls"]
        if call["status"] == "completed"
        for attempt in call["attempts"]
    )
    assert all("consent_status" not in row for row in body["manifest"])

    missing = ops_client.get("/api/trips/trp_missing")
    assert missing.status_code == 404


def test_alert_acknowledge_and_resolve(ops_client):
    home = _home(ops_client)
    mismatch = next(
        alert for alert in home["urgent_alerts"] if alert["type"] == "stop_mismatch"
    )

    ack = ops_client.post(
        f"/api/alerts/{mismatch['id']}/acknowledge",
        json={"actor": "Ops Lead"},
    )
    assert ack.status_code == 200, ack.text
    assert ack.json()["status"] == "acknowledged"
    assert ack.json()["acknowledged_by"] == "Ops Lead"

    resolved = ops_client.post(
        f"/api/alerts/{mismatch['id']}/resolve",
        json={"actor": "Ops Lead"},
    )
    assert resolved.status_code == 200, resolved.text
    assert resolved.json()["status"] == "resolved"
    assert resolved.json()["resolved_at"] is not None
    assert resolved.json()["acknowledged_at"] is not None

    again = ops_client.post(f"/api/alerts/{mismatch['id']}/resolve", json={})
    assert again.status_code == 200
    assert again.json()["status"] == "resolved"

    conflict = ops_client.post(f"/api/alerts/{mismatch['id']}/acknowledge", json={})
    assert conflict.status_code == 409

    missing = ops_client.post("/api/alerts/alt_missing/acknowledge", json={})
    assert missing.status_code == 404


def test_issue_detail_contains_evidence(ops_client):
    rows = _issues(ops_client)
    target = next(row for row in rows if row["category"] == "stop_boarding")
    detail = ops_client.get(f"/api/issues/{target['id']}")
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["passenger"]["name"] == "Meera Joshi"
    assert body["passenger"]["phone_masked"].startswith("••••")
    assert body["feedback"]["overall_rating"] == 1
    assert body["feedback"]["reported_stop_name"] == "Khandala"
    assert len(body["transcript"]) >= 4
    assert [alert["type"] for alert in body["alerts"]] == ["stop_mismatch"]
    assert body["notes"]


def test_ops_demo_seed_is_idempotent(ops_client):
    with SessionLocal() as db:
        before = (
            db.scalar(select(func.count(Trip.id))),
            db.scalar(select(func.count(Issue.id))),
            db.scalar(select(func.count(Alert.id))),
            db.scalar(select(func.count(CallFeedback.id))),
        )
        report = seed_ops_demo(db)
        db.commit()
        after = (
            db.scalar(select(func.count(Trip.id))),
            db.scalar(select(func.count(Issue.id))),
            db.scalar(select(func.count(Alert.id))),
            db.scalar(select(func.count(CallFeedback.id))),
        )
    assert report.created is False
    assert before == after
    assert before[0] == 2

    with SessionLocal() as db:
        issue = db.scalar(select(Issue).where(Issue.status == IssueStatus.RESOLVED))
        assert issue is not None
        assert issue.owner_name and issue.resolution_note and issue.resolved_at
        call_jobs = db.scalars(select(CallJob)).all()
        assert len(call_jobs) == 8

def test_home_reports_the_call_budget(ops_client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "call_budget_inr", 200.0)
    monkeypatch.setattr(settings, "call_max_seconds", 300)

    budget = _home(ops_client)["budget"]

    assert budget["configured_inr"] == 200.0
    assert budget["per_call_cap_seconds"] == 300
    assert budget["wallet_usd"] is None
    assert budget["usd_inr_rate"] > 0
    assert budget["spent_inr"] >= 0
    assert budget["remaining_inr"] == round(200.0 - budget["spent_inr"], 2)
    # The seeded demo calls are mock provider, so nothing is billed.
    assert budget["spent_inr"] == 0
