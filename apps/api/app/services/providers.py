from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4

from ..domain.enums import CallStatus, Language


@dataclass(frozen=True)
class CallRequest:
    """Everything a provider needs to place one call attempt."""

    call_attempt_id: str
    job_id: str
    trip_id: str
    stop_name: str
    passenger_name: str
    phone_e164: str
    language: Language
    attempt_number: int
    is_test: bool


@dataclass(frozen=True)
class CallResult:
    """Terminal outcome reported by a provider for one attempt."""

    status: CallStatus
    provider_call_id: str | None = None
    error: str | None = None
    duration_seconds: int = 0
    summary: str | None = None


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


def build_provider(name: str, outcome: str) -> CallProvider:
    if name == "mock":
        return MockCallProvider(outcome)
    raise ValueError(
        f"Unsupported worker provider {name!r}. M3 supports the mock provider only."
    )
