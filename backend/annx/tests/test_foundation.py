"""Increment 0: dev-database guard, migrations, seed, app startup and sign-in."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select

from annx import migrate
from annx.config import AnnxSettings, UnsafeDatabaseError, assert_dev_database, describe_database
from annx.main import SchemaNotReady, create_app
from annx.models import PartnerProfile
from annx.seed import PARTNERS, seed_all
from annx.tests.conftest import auth
from app.core.db import Base, make_engine
from app.modules.audit import service as audit

# ---------------------------------------------------------------- dev-database guard


@pytest.mark.parametrize(
    "url",
    [
        "sqlite://",
        "sqlite:///./annx_dev.db",
        "sqlite:///C:/tmp/annx_test.db",
        "postgresql+psycopg://u:p@localhost:5432/annx_dev",
        "postgresql+psycopg://u:p@db:5432/annx_dev",
        "postgresql+psycopg://u:p@127.0.0.1:5432/annx_test",
    ],
)
def test_guard_allows_annx_dev_databases(url):
    assert_dev_database(url)


@pytest.mark.parametrize(
    "url",
    [
        "sqlite:///./lifeannx.db",  # the LifeAnnx development database
        "sqlite:///./prod.db",
        "postgresql+psycopg://lifeannx:lifeannx@localhost:5432/lifeannx",  # the LifeAnnx compose database
        "postgresql+psycopg://u:p@prod-db.example.com:5432/annx_dev",  # remote host
        "postgresql+psycopg://u:p@localhost:5433/postgres",
        "mysql://u:p@localhost/annx_dev",
    ],
)
def test_guard_refuses_everything_else(url):
    with pytest.raises(UnsafeDatabaseError):
        assert_dev_database(url)


def test_guard_runs_before_app_and_migrations():
    with pytest.raises(UnsafeDatabaseError):
        create_app(AnnxSettings(env="dev", database_url="sqlite:///./lifeannx.db"))
    with pytest.raises(UnsafeDatabaseError):
        migrate.upgrade("sqlite:///./lifeannx.db")


def test_settings_have_no_production_mode():
    with pytest.raises(ValueError):
        AnnxSettings(env="prod")


def test_describe_database_hides_credentials():
    label = describe_database("postgresql+psycopg://user:secret@localhost:5432/annx_dev")
    assert label == "postgresql:localhost/annx_dev"
    assert "secret" not in describe_database("postgresql+psycopg://user:secret@localhost/annx_dev")


# ---------------------------------------------------------------- migrations


def test_migrations_are_reversible(tmp_path):
    url = f"sqlite:///{(tmp_path / 'annx_roundtrip.db').as_posix()}"
    migrate.upgrade(url)
    assert migrate.current_revision(url) == migrate.head_revision()
    tables = set(inspect(make_engine(url)).get_table_names())
    assert {"tenants", "users", "api_keys", "audit_events", "annx_partner_profile"} <= tables
    migrate.downgrade(url, "base")
    assert migrate.current_revision(url) is None
    assert set(inspect(make_engine(url)).get_table_names()) <= {"annx_alembic_version"}
    migrate.upgrade(url)  # and forward again
    assert migrate.current_revision(url) == migrate.head_revision()


def test_core_tables_match_lifeannx_schema(db_url):
    """The reused core tables have exactly the LifeAnnx columns (an equivalent schema, not a new one)."""
    insp = inspect(make_engine(db_url))
    for name in ("tenants", "users", "api_keys", "audit_events"):
        db_cols = {c["name"] for c in insp.get_columns(name)}
        model_cols = {c.name for c in Base.metadata.tables[name].columns}
        assert db_cols == model_cols, name


def test_app_refuses_to_start_on_unmigrated_database(tmp_path):
    url = f"sqlite:///{(tmp_path / 'annx_empty.db').as_posix()}"
    app = create_app(AnnxSettings(env="test", database_url=url))
    with pytest.raises(SchemaNotReady, match="python -m annx db upgrade"), TestClient(app):
        pass


# ---------------------------------------------------------------- seed


def test_seed_creates_partners_and_users(db, seed):
    profiles = {p.partner_code: p.partner_type for p in db.scalars(select(PartnerProfile))}
    assert profiles == {"SRS01": "distributor", "EAC01": "carrier", "LAX00": "platform", "HVF01": "distributor"}
    assert len(seed.users) == sum(len(p.users) for p in PARTNERS)
    assert all(audit.verify_chain(db, t.id).ok for t in seed.tenants.values())


def test_seed_is_idempotent(database, seed):
    with database.sessionmaker() as s:
        again = seed_all(s)
        s.commit()
        assert again.created is False
        assert s.scalar(select(PartnerProfile).where(PartnerProfile.partner_code == "SRS01")) is not None


# ---------------------------------------------------------------- app and sign-in


def test_healthz_reports_dev_database_and_revision(client):
    body = client.get("/healthz").json()
    assert body["app"] == "annx" and body["env"] == "test"
    assert body["database"].startswith("sqlite:annx_") or body["database"].endswith("/annx_test")
    assert body["schema_revision"] == migrate.head_revision()


def test_me_requires_a_valid_key(client):
    assert client.get("/api/annx/v1/me").status_code == 401
    assert client.get("/api/annx/v1/me", headers={"Authorization": "Bearer nope"}).status_code == 401
    # LifeAnnx demo users share the unified database (plan U1) but are not users of an Annx partner.
    assert client.get("/api/annx/v1/me", headers={"Authorization": "Bearer lax_dev_summit_cm"}).status_code == 403


@pytest.mark.parametrize(
    "persona,code,ptype",
    [("rep", "SRS01", "distributor"), ("carrier_analyst", "EAC01", "carrier"), ("operator", "LAX00", "platform"),
     ("harbor_rep", "HVF01", "distributor")],
)
def test_me_returns_partner(client, persona, code, ptype):
    body = client.get("/api/annx/v1/me", headers=auth(persona)).json()
    assert body["partner_code"] == code and body["partner_type"] == ptype


def test_lifeannx_api_requires_life_access(client):
    # Mounted since plan U1, but only for users with the life business (Annx demo users have annuity only).
    assert client.get("/api/v1/me", headers=auth("rep")).status_code == 403
