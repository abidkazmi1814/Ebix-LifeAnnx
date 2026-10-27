from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration. Every variable is prefixed LIFEANNX_ except ANTHROPIC_API_KEY."""

    model_config = SettingsConfigDict(env_prefix="LIFEANNX_", env_file=".env", extra="ignore")

    env: Literal["dev", "test", "prod"] = "dev"
    database_url: str = "sqlite:///./lifeannx.db"
    # Create tables on startup. MVP only: there are no migrations yet (see README "not yet built").
    auto_create_schema: bool = True
    seed_on_startup: bool = False
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    # AI gateway
    ai_provider: Literal["anthropic", "offline", "off"] = "offline"
    anthropic_api_key: str | None = Field(
        default=None, validation_alias=AliasChoices("ANTHROPIC_API_KEY", "LIFEANNX_ANTHROPIC_API_KEY")
    )
    anthropic_model: str = "claude-opus-5-5"
    ai_effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium"
    ai_timeout_seconds: float = 120.0
    ai_max_tokens: int = 16000
    # Run AI jobs inside the request instead of the background worker (tests, single-process demos).
    ai_jobs_inline: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()
