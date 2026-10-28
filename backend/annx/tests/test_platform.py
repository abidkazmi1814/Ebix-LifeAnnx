"""Unified Ebix LifeAnnx platform (plan U1): one sign-in, business access per user, both businesses on one API."""

import pytest
from sqlalchemy import select

from annx.auth import cli
from annx.auth import service as auth
from annx.platform import access
from annx.platform.access import Business
from app.modules.audit import service as audit
from app.modules.cases.models import Case
from app.modules.identity.models import Tenant, User

from .conftest import auth as annx_auth

ANNX = "/api/annx/v1"
LIFE = "/api/v1"


def lax(who: str) -> dict[str, str]:
    return {"Authorization": f"Bearer lax_dev_{who}"}


def _grant(db, seed, key, business):
    user = seed.users[key]
    access.grant(db, user.tenant_id, user.id, business)
    db.commit()
    return user


# ---------------------------------------------------------------- seeded access (D-3)


def test_seeded_users_hold_the_agreed_businesses(db, seed):
    rep = seed.users["annx_dev_rep"]
    assert access.businesses_of(db, rep.id) == ["annuity"]
    life_user = db.scalar(select(User).where(User.email == "priya.shah@summit.example"))
    assert access.businesses_of(db, life_user.id) == ["life"]


def test_platform_me_lists_businesses_for_any_user(client):
    annuity = client.get(f"{ANNX}/platform/me", headers=annx_auth("rep")).json()
    assert [b["id"] for b in annuity["businesses"]] == ["annuity"] and annuity["annx_partner_code"] == "SRS01"
    life = client.get(f"{ANNX}/platform/me", headers=lax("summit_cm")).json()
    assert [b["id"] for b in life["businesses"]] == ["life"] and life["annx_partner_code"] is None
    assert life["lifeannx_role"] == "case_manager"
    assert client.get(f"{ANNX}/platform/me").status_code == 401


# ---------------------------------------------------------------- server-side enforcement


def test_annuity_only_user_cannot_use_the_life_business(client):
    assert client.get(f"{ANNX}/transactions", headers=annx_auth("rep")).status_code == 200
    r = client.get(f"{LIFE}/cases", headers=annx_auth("rep"))
    assert r.status_code == 403 and "Life Insurance" in r.text
    assert client.get(f"{LIFE}/me", headers=annx_auth("rep")).status_code == 403


def test_life_only_user_cannot_use_the_annuity_business(client):
    assert client.get(f"{LIFE}/cases", headers=lax("summit_cm")).status_code == 200
    for path in ("/transactions", "/business-units", "/product-profiles", "/audit"):
        r = client.get(f"{ANNX}{path}", headers=lax("summit_cm"))
        assert r.status_code == 403 and "Annuity" in r.text, path


def test_revoking_a_business_takes_effect_on_the_next_request(client, db, seed):
    rep = seed.users["annx_dev_rep"]
    assert client.get(f"{ANNX}/transactions", headers=annx_auth("rep")).status_code == 200
    assert access.revoke(db, rep.tenant_id, rep.id, Business.ANNUITY)
    db.commit()
    assert client.get(f"{ANNX}/transactions", headers=annx_auth("rep")).status_code == 403
    assert audit.list_events(db, rep.tenant_id, entity_id=rep.id, action="platform.business_access.revoked")


def test_users_created_in_annx_get_annuity_access(client, db):
    r = client.post(f"{ANNX}/users", headers=annx_auth("firm_admin"),
                    json={"name": "Dana Fox", "email": "dana.fox@srs.example", "persona": "Sales rep"})
    assert r.status_code == 201, r.text
    assert access.businesses_of(db, r.json()["id"]) == ["annuity"]


# ---------------------------------------------------------------- one firm, both businesses (D-1, D-2)


def test_firm_admin_with_both_businesses_switches_without_signing_in_again(client, db, seed):
    sam = _grant(db, seed, "annx_dev_firm_admin", Business.LIFE)
    sam.email = "both.businesses@ebix.example"
    password = "Qa!Both-businesses-7a"
    auth.provision(db, sam, password=password, password_enabled=True, sso_enabled=False)
    db.commit()
    token = client.post(f"{ANNX}/auth/login", json={"email": sam.email, "password": password}).json()["token"]
    bearer = {"Authorization": f"Bearer {token}"}
    me = client.get(f"{ANNX}/platform/me", headers=bearer).json()
    assert [b["id"] for b in me["businesses"]] == ["life", "annuity"]
    assert client.get(f"{ANNX}/transactions", headers=bearer).status_code == 200  # annuity
    life_cases = client.get(f"{LIFE}/cases", headers=bearer)  # life, same session
    assert life_cases.status_code == 200
    # Only the firm's own life cases: the LifeAnnx annuity sample (AN-2088) and other organizations stay out.
    assert sorted(c["case_number"] for c in life_cases.json()) == ["LA-1042", "LA-1055"]


def test_lifeannx_life_cases_are_seeded_into_the_admin_firm(db, seed):
    summit = seed.tenants["annx-summit"]
    cases = {c.case_number: c for c in db.scalars(select(Case).where(Case.tenant_id == summit.id))}
    assert sorted(cases) == ["LA-1042", "LA-1055"]
    assert {c.advisor_user_id for c in cases.values()} == {seed.users["annx_dev_rep"].id}
    lifeannx_summit = db.scalar(select(Tenant).where(Tenant.slug == "summit"))
    assert db.scalar(select(Case.id).where(Case.tenant_id == lifeannx_summit.id,
                                           Case.case_number == "AN-2088"))  # LifeAnnx's own data unchanged


def test_life_workflow_runs_in_the_unified_app(client, db, seed):
    """Readiness check and an AI explanation on a life case, by a Summit Ridge Securities case manager."""
    _grant(db, seed, "annx_dev_ops", Business.LIFE)
    who = annx_auth("ops")
    case_id = next(c["id"] for c in client.get(f"{LIFE}/cases", headers=who).json() if c["case_number"] == "LA-1042")
    run = client.post(f"{LIFE}/cases/{case_id}/readiness-checks", headers=who)
    assert run.status_code == 201, run.text
    job = client.post(f"{LIFE}/ai/jobs", json={"task": "nigo_explain", "case_id": case_id}, headers=who)
    assert job.status_code == 202, job.text
    out = client.get(f"{LIFE}/jobs/{job.json()['job_id']}", headers=who).json()
    assert out["status"] == "succeeded" and out["result"]["ai_generated"] is True


def test_lifeannx_demo_users_keep_working(client):
    rows = client.get(f"{LIFE}/cases", headers=lax("summit_cm")).json()
    assert {"LA-1042", "AN-2088", "LA-1055"} <= {r["case_number"] for r in rows}
    assert "HV-3001" not in {r["case_number"] for r in rows}  # tenant isolation as before


# ---------------------------------------------------------------- admin command


def test_cli_grant_and_revoke(settings, seed, database, monkeypatch, capsys):
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    assert cli.main(["grant", "--email", "alex.rivera@srs.example", "--business", "life,annuity"]) == 0
    assert "life, annuity" in capsys.readouterr().out
    assert cli.main(["grant", "--email", "alex.rivera@srs.example", "--business", "annuity", "--revoke"]) == 0
    with database.sessionmaker() as db:
        assert access.businesses_of(db, seed.users["annx_dev_rep"].id) == ["life"]
    with pytest.raises(SystemExit, match="choose from"):
        cli.main(["grant", "--email", "alex.rivera@srs.example", "--business", "pensions"])
    with pytest.raises(SystemExit, match="No user"):
        cli.main(["grant", "--email", "nobody@srs.example", "--business", "life"])


# ---------------------------------------------------------------- dashboards and Executive Overview (plan U3)


def test_life_dashboard_counts_life_cases_only_and_lists_legacy_annuity_cases(client):
    d = client.get(f"{ANNX}/platform/life-dashboard", headers=lax("summit_cm")).json()
    assert d["scope"] == "all"
    assert d["counts"]["cases"] == 2 and d["counts"]["legacy_annuity_cases"] == 1  # LA-1042, LA-1055 | AN-2088
    assert sorted(c["case_number"] for c in d["recent"]) == ["LA-1042", "LA-1055"]
    assert [c["case_number"] for c in d["legacy_annuity"]] == ["AN-2088"]
    assert d["counts"]["overdue_requirements"] == sum(c["overdue_requirements"] for c in d["recent"])
    assert all(c["overdue_requirements"] for c in d["attention"])


def test_life_dashboard_follows_lifeannx_visibility(client):
    mine = client.get(f"{ANNX}/platform/life-dashboard", headers=lax("summit_advisor2")).json()
    assert mine["scope"] == "mine" and mine["counts"]["cases"] == 0  # Jordan's only case is the annuity AN-2088
    assert [c["case_number"] for c in mine["legacy_annuity"]] == ["AN-2088"]
    assert client.get(f"{ANNX}/platform/life-dashboard", headers=annx_auth("rep")).status_code == 403  # no life


def test_overview_has_a_section_per_business_the_user_has(client, db, seed):
    life_only = client.get(f"{ANNX}/platform/overview", headers=lax("summit_cm")).json()
    assert life_only["annuity"] is None and life_only["life"]["cases"] == 2
    annuity_only = client.get(f"{ANNX}/platform/overview", headers=annx_auth("rep")).json()
    assert annuity_only["life"] is None and annuity_only["annuity"]["transactions"] >= 1
    _grant(db, seed, "annx_dev_firm_admin", Business.LIFE)
    both = client.get(f"{ANNX}/platform/overview", headers=annx_auth("firm_admin")).json()
    assert both["life"]["cases"] == 2 and both["life"]["legacy_annuity_cases"] == 0  # the firm's own life cases
    assert set(both["annuity"]["by_status"]) <= {"pending", "submitted", "under_review", "transmitted", "closed"}
    assert both["annuity"]["transactions"] == sum(both["annuity"]["by_status"].values())


def test_overview_counts_match_each_business_and_change_nothing(client, db):
    from annx.review.models import Notification

    before = db.query(Notification).count()
    reviewer = client.get(f"{ANNX}/platform/overview", headers=annx_auth("reviewer")).json()["annuity"]
    dash = client.get(f"{ANNX}/dashboard", headers=annx_auth("reviewer")).json()
    assert reviewer["review_queue"] == dash["review_queue"]["count"]
    db.expire_all()
    # The Annx dashboard may add review reminders; the overview itself adds none.
    after_dash = db.query(Notification).count()
    client.get(f"{ANNX}/platform/overview", headers=annx_auth("reviewer"))
    db.expire_all()
    assert db.query(Notification).count() == after_dash >= before
    operator = client.get(f"{ANNX}/platform/overview", headers=annx_auth("operator")).json()["annuity"]
    assert operator["awaiting_transmission"] == client.get(f"{ANNX}/dashboard",
                                                           headers=annx_auth("operator")).json()["awaiting_transmission"]
