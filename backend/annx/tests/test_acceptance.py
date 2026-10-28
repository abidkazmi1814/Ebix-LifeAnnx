"""Unified Ebix LifeAnnx platform, plan U4: acceptance criteria 8 and 9, checked directly.

AC-8  Annx workflows remain separated from life insurance business rules.
AC-9  Existing database records and integrations remain intact.
(AC-1…7 are covered in test_platform.py, the web tests and e2e/annx-tests/platform.spec.ts.)
"""

import ast
from pathlib import Path

import sqlalchemy as sa
from sqlalchemy import select, update

from annx import migrate
from annx.config import AnnxSettings
from annx.db import open_database
from annx.platform.access import Business
from annx.seed import seed_all
from annx.tests.conftest import auth
from annx.tests.test_validation import _codes, _complete, _validate
from app.modules.audit import service as audit
from app.modules.identity.models import Tenant
from app.modules.rules.models import Rule, RuleSet, RuleSetStatus

from .test_platform import _grant

ANNX = "/api/annx/v1"
LIFE = "/api/v1"
ANNX_ROOT = Path(__file__).resolve().parents[1]
# The only Annx modules that may touch LifeAnnx's life business: the platform layer that hosts it, the app wiring,
# the seed and the migration that creates its tables. Annx business modules may reuse LifeAnnx's generic expression
# engine (app.modules.rules.engine) but never its life rule sets, rules, cases or reviews.
HOSTS_LIFE = {"platform", "main.py", "seed.py", "migrations", "tests"}
LIFE_BUSINESS = ("app.modules.cases", "app.modules.rules.service", "app.modules.rules.models", "app.modules.review",
                 "app.modules.integrations", "app.seed")


# ---------------------------------------------------------------- AC-8: separate business rules


def test_annx_business_modules_do_not_import_life_business_rules():
    offenders = []
    for path in ANNX_ROOT.rglob("*.py"):
        if path.relative_to(ANNX_ROOT).parts[0] in HOSTS_LIFE:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [node.module or ""] if isinstance(node, ast.ImportFrom) else \
                [a.name for a in node.names] if isinstance(node, ast.Import) else []
            offenders += [f"{path.relative_to(ANNX_ROOT)}: {n}" for n in names if n.startswith(LIFE_BUSINESS)]
    assert offenders == []


def test_changing_life_rules_does_not_change_annuity_validation(client, db, seed):
    tx_id = _complete(client, payments={"premium": 1000, "method": "check", "is_replacement": False})  # one error
    before = _validate(client, tx_id)["latest"]
    summit = seed.tenants["annx-summit"].id
    assert db.scalar(select(RuleSet.id).where(RuleSet.tenant_id == summit, RuleSet.status == RuleSetStatus.ACTIVE))
    # Retire every life rule set of the firm and empty its rules: Annx validation must not notice.
    db.execute(update(RuleSet).where(RuleSet.tenant_id == summit).values(status=RuleSetStatus.RETIRED.value))
    db.execute(sa.delete(Rule).where(Rule.tenant_id == summit))
    db.commit()
    after = _validate(client, tx_id)["latest"]
    assert _codes(after["errors"]) == _codes(before["errors"]) != []
    assert _codes(after["warnings"]) == _codes(before["warnings"])
    assert after["passed"] is before["passed"] is False


def test_life_readiness_findings_come_only_from_life_rules(client, db, seed):
    _grant(db, seed, "annx_dev_firm_admin", Business.LIFE)
    who = auth("firm_admin")
    case_id = next(c["id"] for c in client.get(f"{LIFE}/cases", headers=who).json() if c["case_number"] == "LA-1042")
    run = client.post(f"{LIFE}/cases/{case_id}/readiness-checks", headers=who).json()
    life_codes = set(db.scalars(select(Rule.code).where(Rule.tenant_id == seed.tenants["annx-summit"].id)))
    assert run["findings"] and {f["rule_code"] for f in run["findings"]} <= life_codes
    # …and an annuity application is not a life case: the life API does not know it.
    tx_id = client.get(f"{ANNX}/transactions", headers=auth("rep")).json()[0]["id"]
    assert client.get(f"{LIFE}/cases/{tx_id}", headers=who).status_code == 404


# ---------------------------------------------------------------- AC-9: records and integrations intact


def _columns(url: str) -> dict[str, list[str]]:
    engine = sa.create_engine(url)
    inspector = sa.inspect(engine)
    out = {t: [c["name"] for c in inspector.get_columns(t)] for t in inspector.get_table_names()
           if not t.endswith("alembic_version")}
    engine.dispose()
    return out


def _snapshot(url: str, tables: dict[str, list[str]]) -> dict[str, list]:
    """Every row of the given tables, read through the columns they had before (new columns are not compared)."""
    engine = sa.create_engine(url)
    out = {}
    with engine.connect() as c:
        for t, cols in tables.items():
            listed = ", ".join(f'"{col}"' for col in cols)
            out[t] = sorted(map(tuple, c.execute(sa.text(f'SELECT {listed} FROM "{t}"')).all()), key=repr)
    engine.dispose()
    return out


def test_unified_platform_migrations_leave_existing_records_unchanged(tmp_path):
    url = f"sqlite:///{(tmp_path / 'annx_records.db').as_posix()}"
    migrate.upgrade(url, "0011")  # the schema before the unified platform…
    migrate.upgrade(url, "head")
    database = open_database(AnnxSettings(env="test", database_url=url, outbox_dir=str(tmp_path / "out")))
    with database.sessionmaker() as s:
        seed_all(s)  # …with Annx and LifeAnnx data in it
        s.commit()
    database.engine.dispose()
    migrate.downgrade(url, "0011")
    existing = _columns(url)
    before = _snapshot(url, existing)
    assert sum(map(len, before.values())) > 100

    migrate.upgrade(url, "head")  # 0012, 0013, 0014 again
    assert _snapshot(url, existing) == before  # every pre-existing row exactly as it was
    added = {t: sorted(set(cols) - set(existing[t])) for t, cols in _columns(url).items() if t in existing}
    assert {t: c for t, c in added.items() if c} == {"annx_transaction": ["updated_by"]}  # the only new column
    migrate.downgrade(url, "0011")
    assert _snapshot(url, existing) == before  # and the change is reversible


def test_audit_chains_stay_intact_after_both_businesses_are_used(client, db, seed):
    _grant(db, seed, "annx_dev_firm_admin", Business.LIFE)
    who = auth("firm_admin")
    case_id = client.get(f"{LIFE}/cases", headers=who).json()[0]["id"]
    assert client.post(f"{LIFE}/cases/{case_id}/readiness-checks", headers=who).status_code == 201
    _validate(client, _complete(client))
    for tenant in db.scalars(select(Tenant)):
        result = audit.verify_chain(db, tenant.id)
        assert result.ok, (tenant.slug, result.reason)


def test_lifeannx_integrations_still_work_in_the_unified_app(client, db):
    who = {"Authorization": "Bearer lax_dev_summit_admin"}  # LifeAnnx admin, life business
    body = {"product_type": "term_life", "product_name": "Level Term 10 (fictional)", "carrier_name": "Example Mutual",
            "advisor_email": "alex.rivera@summit.example", "app_data": {}}
    created = client.put(f"{LIFE}/integrations/cases/EAPP-U4-1", json=body, headers=who)
    assert created.status_code == 201, created.text
    again = client.put(f"{LIFE}/integrations/cases/EAPP-U4-1", json=body, headers=who)
    assert again.status_code == 200 and again.json()["case_id"] == created.json()["case_id"]  # idempotent as before
    assert client.get(f"{LIFE}/integrations/imports", headers=who).status_code == 200
    # Annuity-only users cannot use the life integrations.
    assert client.put(f"{LIFE}/integrations/cases/EAPP-U4-2", json=body, headers=auth("firm_admin")).status_code == 403
