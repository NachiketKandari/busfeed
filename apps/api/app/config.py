from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

API_DIR = Path(__file__).resolve().parent.parent
# Local checkout: apps/api -> project root. Container: /app (no second parent).
PROJECT_DIR = API_DIR.parents[1] if len(API_DIR.parents) > 1 else API_DIR.parent
DEFAULT_DB_PATH = API_DIR / "data" / "busfeed.db"


class Settings(BaseSettings):
    app_name: str = "BusFeed"
    app_env: str = "development"
    demo_mode: bool = True
    seed_demo_data: bool = True
    seed_pilot_data: bool = True
    seed_ops_demo: bool = False
    call_mode: str = "mock"
    # Minutes between a stop arrival and the first outbound call attempt.
    # Ops can still override one job with the Reschedule now action.
    call_delay_minutes: int = 8
    company_timezone: str = "Asia/Kolkata"

    # auto: Turso when TURSO_DATABASE_URL is set, otherwise local SQLite.
    # sqlite: always local, even when Turso variables are present.
    # turso: require TURSO_DATABASE_URL.
    db_backend: Literal["auto", "sqlite", "turso"] = "auto"
    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    turso_database_url: str = ""
    turso_auth_token: str = ""

    api_internal_url: str = "http://localhost:8000"
    api_public_url: str = ""

    agent_tool_token: str = ""

    bolna_api_key: str = ""
    bolna_agent_id: str = ""
    bolna_from_number: str = ""
    bolna_webhook_token: str = ""
    bolna_api_base_url: str = "https://api.bolna.ai"
    bolna_http_timeout_seconds: float = 30.0
    test_phone_number: str = ""
    # Comma-separated private pilot numbers. Only these can be dialled.
    live_tester_numbers: str = ""

    # Post-call capture. The full provider webhook is large; only terminal
    # events are stored by default, gzip-compressed as a BLOB.
    store_webhook_payloads: bool = True
    webhook_payload_statuses: str = "completed,no_answer,failed,declined"
    webhook_gzip_level: int = 6
    webhook_payload_max_bytes: int = 10_000_000

    # Worker (M3). The mock provider never places a real call.
    worker_provider: str = "mock"
    mock_call_outcome: Literal["answered", "no_answer", "failed"] = "answered"
    worker_poll_seconds: float = 3.0
    worker_batch_size: int = 10
    worker_stale_seconds: int = 180
    # A live call stays dialing until its final Bolna webhook arrives. Recovery
    # leaves a call with a provider execution id alone for this long.
    worker_live_stale_seconds: int = 1800
    worker_heartbeat_seconds: float = 15.0
    worker_heartbeat_stale_seconds: int = 90

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    model_config = SettingsConfigDict(
        env_file=(PROJECT_DIR / ".env", API_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def bolna_configured(self) -> bool:
        return bool(self.bolna_api_key and self.bolna_agent_id)

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip() for origin in self.cors_origins.split(",") if origin.strip()
        ]

    @property
    def live_tester_number_list(self) -> list[str]:
        raw = self.live_tester_numbers.replace(";", ",")
        candidates = [chunk.strip() for chunk in raw.split(",") if chunk.strip()]
        if not candidates and self.test_phone_number:
            candidates = [self.test_phone_number.strip()]
        unique: list[str] = []
        for number in candidates:
            if number and number not in unique:
                unique.append(number)
        return unique[:3]

    @property
    def webhook_payload_status_set(self) -> set[str]:
        raw = self.webhook_payload_statuses.replace(";", ",")
        return {chunk.strip().lower() for chunk in raw.split(",") if chunk.strip()}

    @property
    def uses_turso(self) -> bool:
        if self.db_backend == "sqlite":
            return False
        if self.db_backend == "turso":
            return True
        return bool(self.turso_database_url.strip())

    @property
    def database_kind(self) -> str:
        if self.uses_turso:
            return "turso"
        if self.database_url.startswith("sqlite"):
            return "sqlite"
        if self.database_url.startswith("postgres"):
            return "postgres"
        return "unknown"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
