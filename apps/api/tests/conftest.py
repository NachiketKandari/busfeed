from __future__ import annotations

import atexit
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_fd, _path = tempfile.mkstemp(prefix="busfeed_test_", suffix=".db")
os.close(_fd)
os.unlink(_path)
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_path).as_posix()}"
os.environ["DEMO_MODE"] = "true"
os.environ["SEED_DEMO_DATA"] = "true"
# Tests must not depend on the developer's private .env integrations.
os.environ["CALL_MODE"] = "mock"
os.environ["BOLNA_API_KEY"] = ""
os.environ["BOLNA_AGENT_ID"] = ""
os.environ["BOLNA_FROM_NUMBER"] = ""
os.environ["BOLNA_WEBHOOK_TOKEN"] = ""
os.environ["AGENT_TOOL_TOKEN"] = ""
os.environ["API_PUBLIC_URL"] = ""
os.environ["TEST_PHONE_NUMBER"] = ""

from app.main import app  # noqa: E402
from app.services.simulator import reset_sessions  # noqa: E402


@atexit.register
def _remove_test_db() -> None:
    try:
        os.remove(_path)
    except OSError:
        pass


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        reset_sessions()
        yield test_client


@pytest.fixture(autouse=True)
def _reset_simulator_sessions():
    reset_sessions()
    yield
    reset_sessions()
