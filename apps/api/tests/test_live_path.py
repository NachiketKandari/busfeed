from __future__ import annotations

import hashlib
import json
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from support import make_seed_riders_callable

from app.config import settings
from app.db import SessionLocal
from app.domain.enums import (
    AlertSeverity,
    AlertStatus,
    AlertType,
    CallJobStatus,
    CallStatus,
    FeedbackSource,
    IssueCategory,
    Language,
)
from app.domain.models import (
    Alert,
    CallAttempt,
    CallControl,
    CallJob,
    Issue,
    StoredWebhook,
    ToolEvent,
)
from app.domain.seed import TRIP_ID, seed_clean_subset
from app.models import Passenger
from app.services.call_jobs import process_due_jobs, recover_stale_jobs
from app.services.providers import (
    BolnaCallProvider,
    CallProviderError,
    CallRequest,
    CallResult,
    build_provider,
)
from app.services.webhook_store import decompress_webhook
from app.timeutils import utcnow

LIVE_PHONE = "+919000000001"


class FakeLiveProvider:
    name = "bolna"

    def __init__(self, execution_id: str = "exec_test_1") -> None:
        self.execution_id = execution_id
        self.requests: list[CallRequest] = []

    def place_call(self, request: CallRequest) -> CallResult:
        self.requests.append(request)
        return CallResult(
            status=CallStatus.IN_PROGRESS,
            provider_call_id=self.execution_id,
            summary="Live Bolna call initiated.",
        )


@pytest.fixture()
def live_client(client, monkeypatch):
    monkeypatch.setattr(settings, "agent_tool_token", "tool-token")
    monkeypatch.setattr(settings, "bolna_webhook_token", "webhook-token")
    monkeypatch.setattr(settings, "bolna_agent_id", "agent_test")
    monkeypatch.setattr(settings, "bolna_api_key", "key_test")
    monkeypatch.setattr(settings, "bolna_from_number", "")
    monkeypatch.setattr(settings, "bolna_api_base_url", "https://api.bolna.test")
    monkeypatch.setattr(settings, "worker_provider", "bolna")

    with SessionLocal() as db:
        seed_clean_subset(db, reset=True)
        make_seed_riders_callable(db)
        passenger = db.get(Passenger, "psg_live_001")
        assert passenger is not None
        passenger.phone_e164 = LIVE_PHONE
        control = db.get(CallControl, "default")
        assert control is not None
        control.calls_paused = False
        control.paused_reason = None
        control.paused_at = None
        db.commit()
    return client


def _trip(client) -> dict:
    response = client.get("/api/conductor/trips/current")
    assert response.status_code == 200, response.text
    return response.json()


def _stop(trip: dict, name: str) -> dict:
    return next(row for row in trip["stops"] if row["name"] == name)


def _arrive(client) -> str:
    trip = _trip(client)
    wakad = _stop(trip, "Wakad")
    response = client.post(
        f"/api/conductor/trips/{trip['id']}/stops/{wakad['id']}/arrive"
    )
    assert response.status_code == 200, response.text
    with SessionLocal() as db:
        job = db.scalar(
            select(CallJob).where(
                CallJob.stop_id == wakad["id"],
                CallJob.manifest_passenger_id == "mfp_demo_001_01",
            )
        )
        assert job is not None
        return job.id


def _mark_due(job_id: str) -> None:
    with SessionLocal() as db:
        job = db.get(CallJob, job_id)
        assert job is not None
        job.due_at = utcnow() - timedelta(minutes=1)
        db.commit()


def _dial(client, provider: FakeLiveProvider | None = None) -> tuple[str, str]:
    job_id = _arrive(client)
    _mark_due(job_id)
    active = provider or FakeLiveProvider()
    with SessionLocal() as db:
        process_due_jobs(db, active, now=utcnow())
    with SessionLocal() as db:
        job = db.scalar(
            select(CallJob)
            .where(CallJob.id == job_id)
            .options(selectinload(CallJob.attempts))
        )
        assert job is not None
        assert job.attempts
        return job.id, job.attempts[0].id


def _agent_headers() -> dict[str, str]:
    return {"X-Agent-Token": "tool-token"}


def _webhook_headers() -> dict[str, str]:
    return {"X-Bolna-Webhook-Token": "webhook-token"}


def _webhook(
    attempt_id: str,
    *,
    status: str = "completed",
    execution_id: str = "exec_test_1",
    **overrides,
) -> dict:
    payload = {
        "id": execution_id,
        "agent_id": "agent_test",
        "status": status,
        "summary": "Passenger rated the journey and shared one issue.",
        "transcript": [
            {"role": "assistant", "content": "Hi, how was your journey?"},
            {"role": "user", "content": "The bus was late, 2 out of 5."},
        ],
        "conversation_duration": 91,
        "total_cost": 8.57,
        "user_data": {"call_attempt_id": attempt_id, "trip_id": TRIP_ID},
    }
    payload.update(overrides)
    return payload


def _job(job_id: str) -> CallJob:
    with SessionLocal() as db:
        job = db.scalar(
            select(CallJob)
            .where(CallJob.id == job_id)
            .options(selectinload(CallJob.attempts).selectinload(CallAttempt.turns))
        )
        assert job is not None
        return job


def test_live_provider_sends_pilot_context_and_keeps_call_pending(live_client):
    captured: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(
            {
                "url": str(request.url),
                "auth": request.headers.get("authorization"),
                "payload": request.read().decode(),
            }
        )
        return httpx.Response(200, json={"execution_id": "exec_provider_1"})

    provider = BolnaCallProvider(transport=httpx.MockTransport(handler))
    request = CallRequest(
        call_attempt_id="att_provider_1",
        job_id="job_provider_1",
        trip_id=TRIP_ID,
        stop_id="stp_demo_001_02",
        stop_name="Wakad",
        trip_route="Pune → Mumbai",
        service_name="Deccan Voyager",
        bus_number="MH-12-PQ-4821",
        conductor_name="Suresh Pawar",
        passenger_name="Riya Kulkarni",
        phone_e164=LIVE_PHONE,
        language=Language.HI,
        attempt_number=1,
        is_test=True,
    )
    result = provider.place_call(request)

    assert result.status is CallStatus.IN_PROGRESS
    assert result.provider_call_id == "exec_provider_1"
    assert captured[0]["url"] == "https://api.bolna.test/call"
    assert captured[0]["auth"] == "Bearer key_test"
    sent = json.loads(captured[0]["payload"])
    assert sent["agent_id"] == "agent_test"
    assert sent["recipient_phone_number"] == LIVE_PHONE
    assert sent["user_data"]["call_attempt_id"] == "att_provider_1"
    assert sent["user_data"]["stop_name"] == "Wakad"
    assert sent["user_data"]["language"] == "hi"
    assert build_provider("bolna", "answered").name == "bolna"


def test_live_provider_requires_bolna_configuration(live_client, monkeypatch):
    provider = BolnaCallProvider()
    base = {
        "call_attempt_id": "att_provider_2",
        "job_id": "job_provider_2",
        "trip_id": TRIP_ID,
        "stop_id": "stp_demo_001_02",
        "stop_name": "Wakad",
        "trip_route": "Pune → Mumbai",
        "service_name": "Deccan Voyager",
        "bus_number": "MH-12-PQ-4821",
        "conductor_name": "Suresh Pawar",
        "passenger_name": "Riya Kulkarni",
        "phone_e164": LIVE_PHONE,
        "language": Language.HI,
        "attempt_number": 1,
        "is_test": False,
    }
    monkeypatch.setattr(settings, "bolna_api_key", "")
    with pytest.raises(CallProviderError):
        provider.place_call(CallRequest(**base))


def test_live_call_stays_dialing_until_completed_webhook(live_client):
    job_id, attempt_id = _dial(live_client)
    job = _job(job_id)
    assert job.status is CallJobStatus.DIALING
    assert job.attempts[0].status is CallStatus.IN_PROGRESS
    assert job.attempts[0].provider_call_id == "exec_test_1"

    response = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(attempt_id),
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["matched"] is True
    assert body["job_status"] == "completed"

    job = _job(job_id)
    assert job.status is CallJobStatus.COMPLETED
    assert job.attempts[0].status is CallStatus.COMPLETED
    assert job.attempts[0].duration_seconds == 91
    assert job.attempts[0].cost_amount == pytest.approx(0.0857)
    assert job.attempts[0].cost_currency == "USD"
    assert len(job.attempts[0].turns) == 2
    assert job.attempts[0].provider_data is not None

    duplicate = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(attempt_id),
        headers=_webhook_headers(),
    )
    assert duplicate.status_code == 200
    assert duplicate.json()["duplicate"] is True


def test_agent_tools_require_configured_and_valid_token(live_client, monkeypatch):
    _, attempt_id = _dial(live_client)
    path = "/api/agent/tools/pilot/trip-context"
    body = {"call_attempt_id": attempt_id}

    assert live_client.post(path, json=body).status_code == 401
    assert (
        live_client.post(
            path, json=body, headers={"X-Agent-Token": "wrong"}
        ).status_code
        == 401
    )
    assert (
        live_client.post(path, json=body, headers=_agent_headers()).status_code == 200
    )

    monkeypatch.setattr(settings, "agent_tool_token", "")
    assert (
        live_client.post(path, json=body, headers=_agent_headers()).status_code == 503
    )


def test_trip_context_and_feedback_tools_write_one_issue(live_client):
    _, attempt_id = _dial(live_client)
    context = live_client.post(
        "/api/agent/tools/pilot/trip-context",
        json={"call_attempt_id": attempt_id},
        headers=_agent_headers(),
    )
    assert context.status_code == 200, context.text
    body = context.json()
    assert body["stop"]["name"] == "Wakad"
    assert body["passenger_first_name"] == "Riya"
    assert body["seat"] == "1A"
    assert body["language"] == "hi"
    assert len(body["stops"]) == 9
    assert body["has_feedback"] is False

    feedback = live_client.post(
        "/api/agent/tools/pilot/record-feedback",
        json={
            "call_attempt_id": attempt_id,
            "overall_rating": 2,
            "feedback_note": "Bus was late and Wakad was not announced.",
            "stop_confirmed": True,
            "callback_requested": True,
            "issue_category": "punctuality",
            "issue_description": "Late arrival and no stop announcement.",
        },
        headers=_agent_headers(),
    )
    assert feedback.status_code == 200, feedback.text
    issue_id = feedback.json()["issue_id"]
    assert issue_id

    again = live_client.post(
        "/api/agent/tools/pilot/record-feedback",
        json={
            "call_attempt_id": attempt_id,
            "overall_rating": 3,
            "feedback_note": "Updated after the passenger clarified.",
        },
        headers=_agent_headers(),
    )
    assert again.status_code == 200
    assert again.json()["issue_id"] == issue_id

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.feedback is not None
        assert attempt.feedback.overall_rating == 3
        assert attempt.feedback.callback_requested is True
        assert attempt.feedback.source is FeedbackSource.AGENT
        assert attempt.issue is not None
        assert attempt.issue.category is IssueCategory.PUNCTUALITY
        assert attempt.issue.severity.value == "medium"
        assert len(attempt.tool_events) == 3


def test_agent_tools_accept_blank_optional_bolna_values(live_client):
    _, attempt_id = _dial(live_client)
    response = live_client.post(
        "/api/agent/tools/pilot/record-feedback",
        json={
            "call_attempt_id": attempt_id,
            "overall_rating": "4",
            "feedback_note": "",
            "stop_confirmed": "",
            "reported_stop_name": "",
            "reached_safely": "",
            "callback_requested": "",
            "issue_category": "",
            "issue_description": "",
            "issue_severity": "",
        },
        headers=_agent_headers(),
    )
    assert response.status_code == 200, response.text

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.feedback is not None
        assert attempt.feedback.overall_rating == 4
        assert attempt.feedback.callback_requested is False
        assert attempt.feedback.feedback_note is None
        assert attempt.issue is None

    mismatch = live_client.post(
        "/api/agent/tools/pilot/flag-stop-mismatch",
        json={
            "call_attempt_id": attempt_id,
            "reported_stop_name": "Hinjewadi",
            "still_onboard": "",
        },
        headers=_agent_headers(),
    )
    assert mismatch.status_code == 200, mismatch.text

    safety = live_client.post(
        "/api/agent/tools/pilot/flag-safety",
        json={
            "call_attempt_id": attempt_id,
            "detail": "Passenger felt unwell.",
            "still_onboard": "",
        },
        headers=_agent_headers(),
    )
    assert safety.status_code == 200, safety.text


def test_stop_mismatch_still_onboard_is_urgent_and_idempotent(live_client):
    _, attempt_id = _dial(live_client)
    first = live_client.post(
        "/api/agent/tools/pilot/flag-stop-mismatch",
        json={
            "call_attempt_id": attempt_id,
            "reported_stop_name": "Hinjewadi",
            "still_onboard": True,
            "detail": "Passenger is still on the bus after Wakad.",
        },
        headers=_agent_headers(),
    )
    assert first.status_code == 200, first.text
    alert_id = first.json()["alert_id"]

    second = live_client.post(
        "/api/agent/tools/pilot/flag-stop-mismatch",
        json={
            "call_attempt_id": attempt_id,
            "reported_stop_name": "Hinjewadi",
            "still_onboard": False,
            "detail": "Passenger got off safely at Hinjewadi.",
        },
        headers=_agent_headers(),
    )
    assert second.status_code == 200
    assert second.json()["alert_id"] == alert_id

    with SessionLocal() as db:
        alert = db.get(Alert, alert_id)
        assert alert is not None
        assert alert.type is AlertType.STOP_MISMATCH
        assert alert.severity is AlertSeverity.URGENT
        assert alert.still_onboard is False
        assert alert.reported_stop_name == "Hinjewadi"

        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.feedback is not None
        assert attempt.feedback.stop_confirmed is False
        assert attempt.feedback.reported_stop_name == "Hinjewadi"
        assert attempt.issue is not None
        assert attempt.issue.category is IssueCategory.STOP_BOARDING
        assert attempt.issue.severity.value == "critical"

    home = live_client.get("/api/ops/home").json()
    assert any(row["type"] == "stop_mismatch" for row in home["urgent_alerts"])


def test_safety_flag_creates_urgent_alert_and_issue(live_client):
    _, attempt_id = _dial(live_client)
    response = live_client.post(
        "/api/agent/tools/pilot/flag-safety",
        json={
            "call_attempt_id": attempt_id,
            "detail": "Passenger felt unsafe after the driver braked hard.",
            "still_onboard": True,
        },
        headers=_agent_headers(),
    )
    assert response.status_code == 200, response.text

    with SessionLocal() as db:
        alert = db.scalar(select(Alert).where(Alert.call_attempt_id == attempt_id))
        assert alert is not None
        assert alert.type is AlertType.SAFETY
        assert alert.severity is AlertSeverity.URGENT
        assert alert.status is AlertStatus.OPEN
        assert alert.still_onboard is True

        issue = db.scalar(select(Issue).where(Issue.call_attempt_id == attempt_id))
        assert issue is not None
        assert issue.category is IssueCategory.SAFETY
        assert issue.severity.value == "critical"

        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.feedback is not None
        assert attempt.feedback.reached_safely is False
        assert "braked" in (attempt.feedback.safety_detail or "")


def test_opted_out_number_is_not_dialled(live_client):
    job_id = _arrive(live_client)
    _mark_due(job_id)
    with SessionLocal() as db:
        passenger = db.scalar(
            select(Passenger).where(Passenger.phone_e164 == LIVE_PHONE)
        )
        assert passenger is not None
        passenger.opted_out_at = utcnow()
        db.commit()

    provider = FakeLiveProvider("exec_opted_out")
    with SessionLocal() as db:
        process_due_jobs(db, provider, now=utcnow())
    assert provider.requests == []
    with SessionLocal() as db:
        job = db.get(CallJob, job_id)
        assert job is not None
        assert job.status is CallJobStatus.CANCELLED
        assert "opted out" in (job.last_error or "")


def test_no_answer_webhook_schedules_one_retry(live_client):
    job_id, attempt_id = _dial(live_client)
    response = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(attempt_id, status="no-answer", transcript=None),
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text
    assert response.json()["retry_scheduled"] is True

    job = _job(job_id)
    assert job.status is CallJobStatus.SCHEDULED
    assert job.attempt_count == 1
    assert job.due_at > utcnow()
    assert job.attempts[0].status is CallStatus.NO_ANSWER

    _mark_due(job_id)
    with SessionLocal() as db:
        process_due_jobs(db, FakeLiveProvider("exec_test_2"), now=utcnow())
    job = _job(job_id)
    assert job.attempt_count == 2
    assert job.status is CallJobStatus.DIALING
    second_attempt_id = max(job.attempts, key=lambda row: row.attempt_number).id

    final = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(
            second_attempt_id,
            status="no-answer",
            execution_id="exec_test_2",
            transcript=None,
        ),
        headers=_webhook_headers(),
    )
    assert final.status_code == 200
    assert final.json()["retry_scheduled"] is False

    job = _job(job_id)
    assert job.status is CallJobStatus.NO_ANSWER
    assert job.attempt_count == 2


def test_webhook_fallback_records_feedback_without_fabricating_alerts(live_client):
    _, attempt_id = _dial(live_client)
    response = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(
            attempt_id,
            transcript=None,
            extracted_data={
                "overall_rating": 4,
                "feedback_note": "Clean bus and helpful conductor.",
                "stop_confirmed": True,
                "callback_requested": False,
            },
        ),
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.feedback is not None
        assert attempt.feedback.overall_rating == 4
        assert attempt.feedback.source is FeedbackSource.FALLBACK
        assert attempt.issue is None

        alerts = db.scalars(
            select(Alert).where(Alert.call_attempt_id == attempt_id)
        ).all()
        assert alerts == []
        fallback = db.scalar(
            select(ToolEvent).where(
                ToolEvent.call_attempt_id == attempt_id,
                ToolEvent.tool == "post_call_extraction",
            )
        )
        assert fallback is not None
        assert fallback.source.value == "webhook"


def test_completed_webhook_is_stored_compressed(live_client):
    _, attempt_id = _dial(live_client)
    transcript = [
        {
            "role": "assistant" if index % 2 == 0 else "user",
            "content": "This is a repeated transcript line for compression. " * 3,
        }
        for index in range(40)
    ]
    payload = _webhook(attempt_id, transcript=transcript)
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    response = live_client.post(
        "/api/webhooks/bolna",
        content=raw,
        headers={**_webhook_headers(), "content-type": "application/json"},
    )
    assert response.status_code == 200, response.text
    assert response.json()["payload_stored"] is True

    with SessionLocal() as db:
        rows = db.scalars(
            select(StoredWebhook).where(StoredWebhook.call_attempt_id == attempt_id)
        ).all()
        assert len(rows) == 1
        row = rows[0]
        assert row.content_encoding == "gzip"
        assert row.status == "completed"
        assert row.payload_bytes == len(raw)
        assert row.compressed_bytes < row.payload_bytes
        assert row.payload_sha256 == hashlib.sha256(raw).hexdigest()
        assert decompress_webhook(row) == raw

        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.provider_data is not None
        assert "transcript" not in attempt.provider_data
        assert len(attempt.turns) == 40


def test_duplicate_webhook_stores_one_payload(live_client):
    _, attempt_id = _dial(live_client)
    payload = _webhook(attempt_id)
    raw = json.dumps(payload).encode("utf-8")
    headers = {**_webhook_headers(), "content-type": "application/json"}

    first = live_client.post("/api/webhooks/bolna", content=raw, headers=headers)
    second = live_client.post("/api/webhooks/bolna", content=raw, headers=headers)
    assert first.status_code == 200
    assert first.json()["payload_stored"] is True
    assert second.status_code == 200
    assert second.json()["duplicate"] is True

    with SessionLocal() as db:
        rows = db.scalars(
            select(StoredWebhook).where(StoredWebhook.call_attempt_id == attempt_id)
        ).all()
        assert len(rows) == 1


def test_non_terminal_webhook_is_not_stored(live_client):
    _, attempt_id = _dial(live_client)
    response = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(attempt_id, status="in-progress", transcript=None),
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text
    assert response.json()["payload_stored"] is False

    with SessionLocal() as db:
        row = db.scalar(
            select(StoredWebhook).where(StoredWebhook.call_attempt_id == attempt_id)
        )
        assert row is None


def test_post_call_mismatch_extraction_creates_alert_and_issue(live_client):
    _, attempt_id = _dial(live_client)
    extracted = {
        "overall_rating": 2,
        "feedback_note": "Wakad was skipped and I stayed on the bus.",
        "stop_confirmed": False,
        "reported_stop_name": "Hinjewadi",
        "still_onboard": True,
        "callback_requested": True,
        "issue_category": "stop_boarding",
        "issue_description": "Stop skipped; passenger still onboard.",
    }
    response = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(attempt_id, transcript=None, extracted_data=extracted),
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text
    assert response.json()["post_call"]["applied"] is True

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.feedback is not None
        assert attempt.feedback.source is FeedbackSource.FALLBACK
        assert attempt.feedback.stop_confirmed is False
        assert attempt.feedback.reported_stop_name == "Hinjewadi"
        assert attempt.feedback.callback_requested is True
        assert attempt.issue is not None
        assert attempt.issue.category is IssueCategory.STOP_BOARDING
        assert attempt.issue.severity.value == "critical"

        alert = db.scalar(
            select(Alert).where(
                Alert.call_attempt_id == attempt_id,
                Alert.type == AlertType.STOP_MISMATCH,
            )
        )
        assert alert is not None
        assert alert.severity is AlertSeverity.URGENT
        assert alert.still_onboard is True
        assert alert.source.value == "system"

        event = db.scalar(
            select(ToolEvent).where(
                ToolEvent.call_attempt_id == attempt_id,
                ToolEvent.tool == "post_call_extraction",
            )
        )
        assert event is not None
        assert event.source.value == "webhook"


def test_post_call_safety_extraction_creates_urgent_alert(live_client):
    _, attempt_id = _dial(live_client)
    extracted = {
        "overall_rating": 1,
        "reached_safely": False,
        "safety_detail": "Felt unsafe after the driver braked hard.",
        "issue_category": "safety",
        "still_onboard": False,
    }
    response = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(attempt_id, transcript=None, extracted_data=extracted),
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.feedback is not None
        assert attempt.feedback.reached_safely is False
        assert attempt.feedback.safety_detail
        assert attempt.issue is not None
        assert attempt.issue.category is IssueCategory.SAFETY
        assert attempt.issue.severity.value == "critical"

        alert = db.scalar(
            select(Alert).where(
                Alert.call_attempt_id == attempt_id,
                Alert.type == AlertType.SAFETY,
            )
        )
        assert alert is not None
        assert alert.severity is AlertSeverity.URGENT


def test_post_call_issue_without_feedback_does_not_create_empty_row(live_client):
    _, attempt_id = _dial(live_client)
    response = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(
            attempt_id,
            transcript=None,
            extracted_data={
                "issue_category": "cleanliness",
                "issue_description": "The floor was dirty near the rear bay.",
            },
        ),
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.feedback is None
        assert attempt.issue is not None
        assert attempt.issue.category is IssueCategory.CLEANLINESS


def test_post_call_transcript_fallback_records_rating_without_alerts(live_client):
    _, attempt_id = _dial(live_client)
    response = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(
            attempt_id,
            transcript=None,
            summary="Passenger rated 4 out of 5 and said the bus was clean.",
        ),
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text
    assert response.json()["post_call"]["source"] == "transcript_fallback"

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.feedback is not None
        assert attempt.feedback.overall_rating == 4
        assert attempt.feedback.source is FeedbackSource.FALLBACK
        assert attempt.issue is None
        assert (
            db.scalars(select(Alert).where(Alert.call_attempt_id == attempt_id)).all()
            == []
        )
        event = db.scalar(
            select(ToolEvent).where(
                ToolEvent.call_attempt_id == attempt_id,
                ToolEvent.tool == "post_call_fallback",
            )
        )
        assert event is not None
        assert event.source.value == "webhook"


def test_post_call_extraction_does_not_override_agent_evidence(live_client):
    _, attempt_id = _dial(live_client)
    agent = live_client.post(
        "/api/agent/tools/pilot/flag-safety",
        json={
            "call_attempt_id": attempt_id,
            "detail": "Agent-captured safety detail.",
            "still_onboard": True,
        },
        headers=_agent_headers(),
    )
    assert agent.status_code == 200, agent.text
    agent_alert_id = agent.json()["alert_id"]

    response = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(
            attempt_id,
            transcript=None,
            extracted_data={
                "overall_rating": 2,
                "reached_safely": False,
                "issue_category": "safety",
                "issue_severity": "low",
                "safety_detail": "Webhook detail should not downgrade the alert.",
            },
        ),
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.feedback is not None
        assert attempt.feedback.source is FeedbackSource.AGENT
        assert attempt.issue is not None
        assert attempt.issue.category is IssueCategory.SAFETY
        assert attempt.issue.severity.value == "critical"

        alerts = db.scalars(
            select(Alert).where(Alert.call_attempt_id == attempt_id)
        ).all()
        assert len(alerts) == 1
        assert alerts[0].id == agent_alert_id
        assert alerts[0].severity is AlertSeverity.URGENT
        assert alerts[0].source.value == "agent"


def test_webhook_token_and_agent_checks(live_client, monkeypatch):
    _, attempt_id = _dial(live_client)
    payload = _webhook(attempt_id)

    assert live_client.post("/api/webhooks/bolna", json=payload).status_code == 401
    assert (
        live_client.post(
            "/api/webhooks/bolna",
            json=payload,
            headers={"X-Bolna-Webhook-Token": "wrong"},
        ).status_code
        == 401
    )
    assert (
        live_client.post(
            "/api/webhooks/bolna",
            json={**payload, "agent_id": "other_agent"},
            headers=_webhook_headers(),
        ).status_code
        == 403
    )

    monkeypatch.setattr(settings, "bolna_webhook_token", "")
    assert (
        live_client.post(
            "/api/webhooks/bolna",
            json=payload,
            headers=_webhook_headers(),
        ).status_code
        == 503
    )


def test_recovery_leaves_live_attempt_until_window_expires(live_client):
    job_id, attempt_id = _dial(live_client)
    started = utcnow() - timedelta(minutes=5)
    with SessionLocal() as db:
        job = db.get(CallJob, job_id)
        attempt = db.get(CallAttempt, attempt_id)
        assert job is not None and attempt is not None
        job.updated_at = started
        attempt.started_at = started
        db.commit()

        recovery = recover_stale_jobs(db, now=utcnow(), stale_seconds=180)
        assert recovery == {"requeued": 0, "failed": 0}
        db.refresh(job)
        assert job.status is CallJobStatus.DIALING

        old = utcnow() - timedelta(minutes=31)
        job.updated_at = old
        attempt.started_at = old
        db.commit()
        recovery = recover_stale_jobs(db, now=utcnow(), stale_seconds=180)
        assert recovery["failed"] == 1
        db.refresh(job)
        assert job.status is CallJobStatus.FAILED
        db.refresh(attempt)
        assert attempt.status is CallStatus.FAILED
        assert "webhook" in (attempt.error_message or "")


def test_late_night_context_flag(live_client, monkeypatch):
    _, attempt_id = _dial(live_client)
    from app.services import live_agent

    night = utcnow().replace(hour=17, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(live_agent, "utcnow", lambda: night)
    response = live_client.post(
        "/api/agent/tools/pilot/trip-context",
        json={"call_attempt_id": attempt_id},
        headers=_agent_headers(),
    )
    assert response.status_code == 200
    assert response.json()["late_night"] is True
    assert response.json()["ask_safety"] is True

    day = utcnow().replace(hour=6, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(live_agent, "utcnow", lambda: day)
    response = live_client.post(
        "/api/agent/tools/pilot/trip-context",
        json={"call_attempt_id": attempt_id},
        headers=_agent_headers(),
    )
    assert response.status_code == 200
    assert response.json()["late_night"] is False


def test_completed_webhook_stores_the_call_recording(live_client):
    _, attempt_id = _dial(live_client)
    url = "https://recordings.bolna.example/calls/exec_test_1.mp3"
    response = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(attempt_id, recording_url=url),
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.recording_url == url
        assert len(attempt.turns) == 2

    detail = live_client.get(f"/api/feedback/{attempt_id}")
    assert detail.status_code == 200, detail.text
    body = detail.json()
    assert body["recording_url"] == url
    assert len(body["transcript"]) == 2


def test_recording_is_read_from_telephony_data_after_a_duplicate(live_client):
    _, attempt_id = _dial(live_client)
    first = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(attempt_id),
        headers=_webhook_headers(),
    )
    assert first.status_code == 200, first.text

    late = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(
            attempt_id,
            telephony_data={"call_sid": "CA123", "recording_url": "https://carrier.example/r.wav"},
        ),
        headers=_webhook_headers(),
    )
    assert late.status_code == 200, late.text
    assert late.json().get("duplicate") is True

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.recording_url == "https://carrier.example/r.wav"


def test_webhook_without_user_data_routes_by_agent(live_client):
    """Bolna does not echo user_data on every event; the agent id is enough."""
    _, attempt_id = _dial(live_client)
    payload = _webhook(attempt_id)
    payload.pop("user_data")
    response = live_client.post(
        "/api/webhooks/bolna",
        json=payload,
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text
    assert response.json()["matched"] is True

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.status is CallStatus.COMPLETED
        assert len(attempt.turns) == 2


def test_webhook_ignores_non_http_recording_values(live_client):
    _, attempt_id = _dial(live_client)
    response = live_client.post(
        "/api/webhooks/bolna",
        json=_webhook(attempt_id, recording_url="not-a-url"),
        headers=_webhook_headers(),
    )
    assert response.status_code == 200, response.text

    with SessionLocal() as db:
        attempt = db.get(CallAttempt, attempt_id)
        assert attempt is not None
        assert attempt.recording_url is None
