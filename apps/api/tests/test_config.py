from __future__ import annotations

import pytest
from app.config import Settings
from pydantic import ValidationError


def _settings(**kwargs) -> Settings:
    values = {
        "_env_file": None,
        "database_url": "sqlite:///./data/busfeed.db",
        "turso_database_url": "",
        "turso_auth_token": "",
    }
    values.update(kwargs)
    return Settings(**values)


def test_sqlite_backend_ignores_stray_turso_settings():
    settings = _settings(
        db_backend="sqlite",
        turso_database_url="libsql://example.turso.io",
        turso_auth_token="unused",
    )
    assert settings.uses_turso is False
    assert settings.database_kind == "sqlite"


def test_auto_backend_uses_turso_only_when_url_is_set():
    local = _settings(db_backend="auto")
    assert local.uses_turso is False
    assert local.database_kind == "sqlite"

    blank = _settings(db_backend="auto", turso_database_url="   ")
    assert blank.uses_turso is False
    assert blank.database_kind == "sqlite"

    hosted = _settings(
        db_backend="auto",
        turso_database_url="libsql://example.turso.io",
    )
    assert hosted.uses_turso is True
    assert hosted.database_kind == "turso"


def test_turso_backend_is_explicit():
    settings = _settings(
        db_backend="turso",
        turso_database_url="libsql://example.turso.io",
    )
    assert settings.uses_turso is True
    assert settings.database_kind == "turso"


def test_invalid_backend_is_rejected():
    with pytest.raises(ValidationError):
        _settings(db_backend="mysql")
