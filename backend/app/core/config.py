"""Centralized application configuration powered by Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=str(DEFAULT_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "SmartCanteen AI"
    app_env: str = "development"
    app_version: str = "1.0.0"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"

    # Server
    host: str = "127.0.0.1"
    port: int = 8000

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database
    database_url: str = "sqlite:///./data/smartcanteen.db"

    # Security / JWT
    jwt_secret_key: str = "insecure-dev-override-required-in-env-min-32-chars"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    # Canteen Defaults
    canteen_timezone: str = "Asia/Kolkata"
    tax_rate_percent: float = 5.0

    # Optional AI / LLM Integration
    llm_provider: str = "none"
    llm_api_key: str = ""
    llm_model: str = ""

    # Background Scheduler
    enable_scheduler: bool = False

    @property
    def cors_origin_list(self) -> List[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_database_url(self) -> str:
        """Resolve relative SQLite file paths relative to the backend directory."""
        if self.database_url.startswith("sqlite:///./"):
            relative_path = self.database_url.replace("sqlite:///./", "", 1)
            db_path = (BACKEND_DIR / relative_path).resolve()
            db_path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{db_path.as_posix()}"
        return self.database_url

    @property
    def is_sqlite(self) -> bool:
        """Return True when the configured database engine is SQLite."""
        return self.resolved_database_url.startswith("sqlite:")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached singleton Settings instance."""
    return Settings()


settings = get_settings()
