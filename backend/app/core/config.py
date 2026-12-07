"""Application configuration loaded from environment variables and `.env`."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central typed settings for the FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "AI-Assisted Code Review & Debugging Platform"
    app_version: str = "0.1.0"
    app_env: Literal["development", "testing", "production"] = "development"
    debug: bool = True
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # Input limits (bytes)
    max_code_size_bytes: int = Field(default=102_400, ge=1024, le=5_242_880)
    max_upload_size_bytes: int = Field(default=262_144, ge=1024, le=10_485_760)

    # Rate limiting (sliding window per client IP)
    rate_limit_enabled: bool = True
    rate_limit_requests_per_minute: int = Field(default=120, ge=1, le=10_000)

    # CORS origins (comma-separated string in .env)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database (PostgreSQL in production/Docker; SQLite supported for isolated tests)
    database_url: str = (
        "postgresql+psycopg://postgres:change_me_local_only@localhost:5432/code_review_platform"
    )
    db_echo: bool = False

    # Authentication (optional in local single-user mode unless AUTH_REQUIRED=true)
    auth_required: bool = False
    jwt_secret_key: str = "local-dev-secret-change-in-production-32chars"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    # Optional AI & Sandbox configuration flags
    ai_enabled: bool = True
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5-coder:1.5b"
    ollama_connect_timeout_seconds: float = Field(default=3.0, ge=0.5, le=30.0)
    ollama_timeout_seconds: float = Field(default=60.0, ge=1.0, le=300.0)
    ollama_max_retries: int = Field(default=2, ge=0, le=5)
    ollama_max_response_bytes: int = Field(default=65_536, ge=1024, le=524_288)

    # Isolated Docker test validation sandbox (Phase 5)
    sandbox_enabled: bool = False
    sandbox_image: str = "python:3.13-slim"
    sandbox_timeout_seconds: int = Field(default=10, ge=2, le=60)
    sandbox_memory_limit: str = "256m"
    sandbox_cpu_limit: str = "0.5"

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        """Normalize and validate standard Python logging level names."""
        normalized = value.strip().upper()
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        if normalized not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of {sorted(allowed)}")
        return normalized

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
