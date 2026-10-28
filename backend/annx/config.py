from functools import lru_cache
from pathlib import PurePath
from typing import Literal
from urllib.parse import urlsplit

from pydantic_settings import BaseSettings, SettingsConfigDict

# Annx only ever runs against a development or test database. These names are the allow-list.
ALLOWED_PG_DATABASES = {"annx_dev", "annx_test"}
ALLOWED_PG_HOSTS = {"localhost", "127.0.0.1", "::1", "db"}  # "db" = docker-compose service


class UnsafeDatabaseError(RuntimeError):
    """Raised when Annx is pointed at a database that is not an Annx development or test database."""


class AnnxSettings(BaseSettings):
    """Annx configuration. Variables are prefixed ANNX_; see backend/annx/.env.example."""

    model_config = SettingsConfigDict(env_prefix="ANNX_", env_file=".env.annx", extra="ignore")

    env: Literal["dev", "test"] = "dev"  # there is deliberately no production value
    database_url: str = "sqlite:///./annx_dev.db"
    cors_origins: list[str] = ["http://localhost:5273", "http://127.0.0.1:5273"]
    check_schema_on_startup: bool = True
    outbox_dir: str = "./annx_outbox"  # simulated DTCC files are written under <outbox_dir>/dtcc (PD-10)
    # AI assistance (LA-AI): offline (deterministic, no network) by default; "off" switches it off entirely
    ai_provider: Literal["offline", "off", "anthropic"] = "offline"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-opus-5-5"
    ai_effort: str = "medium"
    ai_timeout_seconds: int = 120
    ai_max_tokens: int = 16000
    # Sign-in (LA-ACC-01…05). Sessions end after 20 idle minutes (SPEC distributor baseline) or 8 hours.
    web_url: str = "http://localhost:5273"  # where the sign-in, reset and SSO pages are served
    session_idle_minutes: int = 20
    session_max_hours: int = 8
    login_max_failures: int = 5
    login_lock_minutes: int = 15
    # Corporate SSO (OpenID Connect, authorization code + PKCE). Empty issuer = SSO not configured.
    # The client secret belongs in .env.annx or the environment, never in code or git.
    sso_issuer: str = ""
    sso_client_id: str = ""
    sso_client_secret: str = ""
    sso_provider_name: str = "Corporate SSO"
    sso_scopes: str = "openid email profile"


@lru_cache
def get_settings() -> AnnxSettings:
    return AnnxSettings()


def assert_dev_database(url: str) -> None:
    """Refuse any database that is not clearly an Annx development/test database.

    SQLite: in-memory, or a file whose name starts with "annx_". Postgres: a local host and a database name in
    ALLOWED_PG_DATABASES. Anything else (including the LifeAnnx databases) is rejected.
    """
    if url in ("sqlite://", "sqlite:///:memory:"):
        return
    if url.startswith("sqlite"):
        path = url.split("///", 1)[-1]
        if PurePath(path).name.startswith("annx_"):
            return
        raise UnsafeDatabaseError(f"SQLite file must be named annx_*.db for Annx, got {PurePath(path).name!r}")
    if url.startswith("postgresql"):
        parts = urlsplit(url)
        name = parts.path.lstrip("/")
        if parts.hostname not in ALLOWED_PG_HOSTS:
            raise UnsafeDatabaseError(f"Annx only connects to a local Postgres; host {parts.hostname!r} refused")
        if name not in ALLOWED_PG_DATABASES:
            raise UnsafeDatabaseError(f"Postgres database must be one of {sorted(ALLOWED_PG_DATABASES)}, got {name!r}")
        return
    raise UnsafeDatabaseError("Annx supports SQLite or local Postgres development databases only")


def describe_database(url: str) -> str:
    """Database label without credentials, for health output and logs."""
    if url.startswith("sqlite"):
        return "sqlite:" + (PurePath(url.split("///", 1)[-1]).name if "///" in url else "memory")
    parts = urlsplit(url)
    return f"postgresql:{parts.hostname}/{parts.path.lstrip('/')}"
