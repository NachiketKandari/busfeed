from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol
from uuid import uuid4

import httpx

from ..config import settings
from ..domain.enums import CallStatus, Language
from ..domain.phone import normalize_e164


@dataclass(frozen=True)
class CallRequest:
    """Everything a provider needs to place one call attempt."""

    call_attempt_id: str
    job_id: str
    trip_id: str
    stop_id: str
    stop_name: str
    trip_route: str
    service_name: str
    bus_number: str
    conductor_name: str
    passenger_name: str
    phone_e164: str
    language: Language
    attempt_number: int
    is_test: bool


@dataclass(frozen=True)
class CallResult:
    """Outcome reported by a provider for one attempt.

    A live provider returns ``IN_PROGRESS`` once Bolna accepts the call. The
    worker keeps the job dialing and the final webhook completes it.
    """

    status: CallStatus
    provider_call_id: str | None = None
    error: str | None = None
    duration_seconds: int = 0
    summary: str | None = None
    cost_amount: float = 0.0


class CallProviderError(RuntimeError):
    pass


class CallProvider(Protocol):
    name: str

    def place_call(self, request: CallRequest) -> CallResult: ...


class MockCallProvider:
    """Deterministic provider for local development and tests.

    It never touches the telephone network. The outcome is chosen by
    ``MOCK_CALL_OUTCOME`` so the retry paths can be exercised without keys.
    """

    name = "mock"

    def __init__(self, outcome: str = "answered") -> None:
        if outcome not in {"answered", "no_answer", "failed"}:
            raise ValueError("MOCK_CALL_OUTCOME must be answered, no_answer or failed.")
        self.outcome = outcome

    def place_call(self, request: CallRequest) -> CallResult:
        if self.outcome == "answered":
            return CallResult(
                status=CallStatus.COMPLETED,
                provider_call_id=f"mock_{uuid4().hex}",
                duration_seconds=90,
                summary=(
                    f"Mock call completed for {request.passenger_name} "
                    f"at {request.stop_name}."
                ),
            )
        if self.outcome == "no_answer":
            return CallResult(
                status=CallStatus.NO_ANSWER,
                error="No answer (mock provider).",
            )
        return CallResult(
            status=CallStatus.FAILED,
            error="Call failed before connecting (mock provider).",
        )


class BolnaCallProvider:
    """Live Bolna provider for the private pilot.

    The worker only stores the execution id. Feedback, issues and alerts are
    written by the agent tools during the call; the webhook finalizes the
    attempt and transcript.
    """

    name = "bolna"

    def __init__(
        self,
        *,
        timeout: float | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.timeout = timeout or settings.bolna_http_timeout_seconds
        self.transport = transport

    def _payload(self, request: CallRequest) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "agent_id": settings.bolna_agent_id,
            "recipient_phone_number": request.phone_e164,
            "user_data": {
                "call_attempt_id": request.call_attempt_id,
                "job_id": request.job_id,
                "trip_id": request.trip_id,
                "stop_id": request.stop_id,
                "stop_name": request.stop_name,
                "passenger_name": request.passenger_name.split()[0],
                "language": request.language.value,
                "route": request.trip_route,
                "service_name": request.service_name,
                "bus_number": request.bus_number,
                "conductor_name": request.conductor_name,
            },
        }
        if settings.bolna_from_number:
            payload["from_phone_number"] = settings.bolna_from_number
        return payload

    def place_call(self, request: CallRequest) -> CallResult:
        if not settings.bolna_configured:
            raise CallProviderError(
                "Bolna is not configured. Set BOLNA_API_KEY and BOLNA_AGENT_ID."
            )
        if not request.is_test:
            raise CallProviderError(
                "Refusing to dial a passenger who is not a live tester."
            )
        if settings.demo_mode and settings.test_phone_number:
            test_number = normalize_e164(settings.test_phone_number)
            if test_number and normalize_e164(request.phone_e164) != test_number:
                raise CallProviderError(
                    "Demo mode only dials the configured TEST_PHONE_NUMBER."
                )

        payload = self._payload(request)
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport) as client:
                response = client.post(
                    f"{settings.bolna_api_base_url.rstrip('/')}/call",
                    headers={
                        "Authorization": f"Bearer {settings.bolna_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        except httpx.HTTPError as exc:
            raise CallProviderError(f"Could not reach Bolna: {exc}") from exc

        if response.status_code >= 400:
            raise CallProviderError(
                f"Bolna returned HTTP {response.status_code}: {response.text[:300]}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise CallProviderError("Bolna returned a non-JSON response.") from exc

        execution_id = str(data.get("execution_id") or data.get("id") or "").strip()
        if not execution_id:
            raise CallProviderError(
                "Bolna accepted the call but returned no execution id."
            )
        return CallResult(
            status=CallStatus.IN_PROGRESS,
            provider_call_id=execution_id,
            summary="Live Bolna call initiated.",
        )


def build_provider(name: str, outcome: str) -> CallProvider:
    normalized = (name or "mock").strip().lower()
    if normalized == "mock":
        return MockCallProvider(outcome)
    if normalized == "bolna":
        if not settings.bolna_configured:
            raise ValueError(
                "WORKER_PROVIDER=bolna requires BOLNA_API_KEY and BOLNA_AGENT_ID."
            )
        return BolnaCallProvider()
    raise ValueError(f"Unsupported worker provider {name!r}. Use 'mock' or 'bolna'.")
