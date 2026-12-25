from functools import lru_cache
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Krikbuzz Live"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://krikbuzz:krikbuzz@localhost:5432/krikbuzz"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "dev-only-change-in-production-use-at-least-32-bytes-key"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440

    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    admin_name: str = "Match Admin"
    admin_email: str = "admin@krikbuzz.live"
    admin_password: str = "AdminStrongPassword123!"

    simulator_enabled: bool = True
    simulator_ball_interval_seconds: float = 2.0
    demo_match_id: str = "demo"
    match_overs_per_innings: int = 20

    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "gemma3:1b"
    ollama_timeout_seconds: float = 30.0
    ai_background_enabled: bool = True
    ai_background_provider: Literal["", "ollama", "auto", "groq", "gemini", "none"] = ""
    ai_ball_commentary_enabled: bool = True
    gemini_fallback: bool = False
    ai_provider: Literal["ollama", "auto", "groq", "gemini", "none"] = "ollama"
    ai_timeout_seconds: float = 4.0

    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_timeout_seconds: float = 4.0
    gemini_moderation_timeout_seconds: float = 2.5

    chat_rate_limit_max: int = 5
    chat_rate_limit_window_seconds: int = 10

    @field_validator("simulator_ball_interval_seconds")
    @classmethod
    def clamp_interval(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("SIMULATOR_BALL_INTERVAL_SECONDS must be positive")
        return value

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.app_env in {"production", "staging"}:
            if self.jwt_secret == "dev-only-change-in-production-use-at-least-32-bytes-key":
                raise ValueError("JWT_SECRET must be overridden in production/staging")
            if self.admin_password == "AdminStrongPassword123!":
                raise ValueError("ADMIN_PASSWORD must be overridden in production/staging")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
