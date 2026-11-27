from functools import lru_cache
from pathlib import Path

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
    call_mode: str = "mock"
    company_timezone: str = "Asia/Kolkata"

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
    test_phone_number: str = ""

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
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def database_kind(self) -> str:
        if self.turso_database_url:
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
