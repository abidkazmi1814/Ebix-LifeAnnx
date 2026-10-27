"""Test fixtures.

Tests run on in-memory SQLite by default. Set LIFEANNX_TEST_DATABASE_URL to run the same
suite on Postgres (CI does both). Each test gets a freshly created and seeded schema.
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.db import Database
from app.main import create_app
from app.seed import SeedResult, seed_all

TEST_DB_URL = os.environ.get("LIFEANNX_TEST_DATABASE_URL", "sqlite://")


def auth(name: str) -> dict[str, str]:
    """Headers for a seeded dev user, e.g. auth("summit_advisor")."""
    return {"Authorization": f"Bearer lax_dev_{name}"}


@pytest.fixture
def settings() -> Settings:
    return Settings(
        env="test",
        database_url=TEST_DB_URL,
        auto_create_schema=False,
        ai_provider="offline",
        ai_jobs_inline=True,
        anthropic_api_key=None,
    )


@pytest.fixture
def database() -> Iterator[Database]:
    database = Database(TEST_DB_URL)
    database.drop_all()
    database.create_all()
    yield database
    database.engine.dispose()


@pytest.fixture
def seed(database: Database) -> SeedResult:
    with database.sessionmaker() as s:
        result = seed_all(s)
        s.commit()
    return result


@pytest.fixture
def db(database: Database, seed: SeedResult) -> Iterator[Session]:
    with database.sessionmaker() as s:
        yield s


@pytest.fixture
def client(settings: Settings, database: Database, seed: SeedResult) -> Iterator[TestClient]:
    app = create_app(settings, database)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def make_client(settings: Settings, database: Database, seed: SeedResult):
    """Build a client with a specific AI provider and/or settings overrides."""
    opened: list[TestClient] = []

    def _make(provider=None, **overrides) -> TestClient:
        app = create_app(settings.model_copy(update=overrides), database, ai_provider=provider)
        c = TestClient(app)
        c.__enter__()
        opened.append(c)
        return c

    yield _make
    for c in opened:
        c.__exit__(None, None, None)
