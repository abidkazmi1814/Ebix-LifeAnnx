"""Annx test fixtures.

Each test gets a fresh SQLite file (annx_test.db in a temporary folder) migrated to head and seeded. Set
ANNX_TEST_DATABASE_URL to a Postgres annx_test database to run the same suite there.
Run with: python -m pytest annx/tests
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from annx import migrate
from annx.config import AnnxSettings
from annx.db import open_database
from annx.main import create_app
from annx.seed import SeedResult, seed_all
from app.core.db import Database


def auth(persona: str) -> dict[str, str]:
    """Headers for a seeded synthetic user, e.g. auth("rep") → key annx_dev_rep."""
    return {"Authorization": f"Bearer annx_dev_{persona}"}


@pytest.fixture
def db_url(tmp_path) -> Iterator[str]:
    url = os.environ.get("ANNX_TEST_DATABASE_URL") or f"sqlite:///{(tmp_path / 'annx_test.db').as_posix()}"
    migrate.downgrade(url, "base")  # no-op on a new file; resets a reused Postgres test database
    migrate.upgrade(url, "head")
    yield url
    migrate.downgrade(url, "base")


@pytest.fixture
def settings(db_url: str, tmp_path) -> AnnxSettings:
    return AnnxSettings(env="test", database_url=db_url, outbox_dir=str(tmp_path / "outbox"))


@pytest.fixture
def database(settings: AnnxSettings) -> Iterator[Database]:
    database = open_database(settings)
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
def client(settings: AnnxSettings, database: Database, seed: SeedResult) -> Iterator[TestClient]:
    with TestClient(create_app(settings, database)) as c:
        yield c
