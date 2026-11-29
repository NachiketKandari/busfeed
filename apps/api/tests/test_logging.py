from __future__ import annotations

import json

import pytest

from app.logging import (
    REQUEST_ID,
    get_logger,
    init_sentry,
    reset_logging,
    setup_logging,
)


@pytest.fixture(autouse=True)
def _clean_logging():
    reset_logging()
    yield
    reset_logging()


def test_setup_logging_writes_and_rotates_a_file(tmp_path):
    log_path = setup_logging(
        "test",
        force=True,
        log_dir=tmp_path,
        log_file="rotating.log",
        level="DEBUG",
        to_file=True,
        json_format=False,
        max_bytes=400,
        backup_count=2,
    )
    assert log_path == tmp_path / "rotating.log"

    token = REQUEST_ID.set("req-abc123")
    try:
        logger = get_logger("test.runner")
        for index in range(40):
            logger.info("line %s", index)
    finally:
        REQUEST_ID.reset(token)

    assert log_path.exists()
    assert (tmp_path / "rotating.log.1").exists()
    assert "req-abc123" in log_path.read_text(encoding="utf-8")


def test_json_logging_keeps_caller_extra_fields(tmp_path):
    setup_logging(
        "test",
        force=True,
        log_dir=tmp_path,
        log_file="json.log",
        level="INFO",
        to_file=True,
        json_format=True,
    )
    get_logger("test.json").info(
        "job finished",
        extra={"job_id": "job_1", "attempt": 2},
    )

    lines = (tmp_path / "json.log").read_text(encoding="utf-8").splitlines()
    payload = json.loads(lines[-1])
    assert payload["message"] == "job finished"
    assert payload["level"] == "INFO"
    assert payload["logger"] == "busfeed.test.json"
    assert payload["job_id"] == "job_1"
    assert payload["attempt"] == 2
    assert payload["request_id"] == "-"


def test_file_logging_can_be_disabled(tmp_path):
    log_path = setup_logging(
        "test",
        force=True,
        log_dir=tmp_path,
        to_file=False,
    )
    assert log_path is None
    assert not list(tmp_path.iterdir())


def test_setup_logging_is_idempotent(tmp_path):
    first = setup_logging(
        "test", force=True, log_dir=tmp_path, log_file="one.log", to_file=True
    )
    second = setup_logging("test", log_dir=tmp_path, log_file="two.log", to_file=True)
    assert first == second == tmp_path / "one.log"


def test_sentry_stays_off_without_a_dsn():
    assert init_sentry("test") is False


def test_requests_get_a_correlation_header(client):
    response = client.get("/api/health")
    assert response.headers.get("x-request-id")
