"""PRD gap assessment, Phase 3: new life cases from a configurable life product catalogue (FR-005, FR-006, FR-007,
BR-03, BR-05, BR-06, BR-09, AC-03, AC-04, EC-08). LifeAnnx's own code is unchanged; these go through its services."""

from sqlalchemy import select

from annx.platform.life import LifeCaseOrigin
from annx.tests.conftest import auth as annx_auth
from app.modules.audit import service as audit

API = "/api/annx/v1/platform"
LIFE = "/api/v1"


def lax(who: str, **extra: str) -> dict[str, str]:
    return {"Authorization": f"Bearer lax_dev_{who}", **extra}


def _product(**over):
    return {"code": "WL-TEST", "name": "Whole Life Test (fictional)", "carrier_name": "Example Mutual Life (fictional)",
            "product_type": "whole_life", **over}


def _new_case(client, who="summit_advisor", code="TERM-20", **extra):
    r = client.post(f"{API}/life-cases", json={"product_code": code, **extra}, headers=lax(who))
    assert r.status_code in (200, 201), r.text
    return r.json()


def _save(client, case_id, section, value, who="summit_advisor", version=None):
    return client.put(f"{API}/life-cases/{case_id}/sections/{section}",
                      json={"value": value, "expected_version": version}, headers=lax(who))


# ---------------------------------------------------------------- catalogue


def test_catalogue_is_seeded_and_life_only(client):
    codes = [p["code"] for p in client.get(f"{API}/life-products", headers=lax("summit_cm")).json()]
    assert sorted(codes) == ["IUL-SUMMIT", "TERM-20", "TERM-30"]
    assert client.get(f"{API}/life-products", headers=annx_auth("rep")).status_code == 403  # no life business


def test_catalogue_changes_are_validated_versioned_and_audited(client, db, seed):
    admin = lax("summit_admin")
    assert client.post(f"{API}/life-products", json=_product(), headers=lax("summit_cm")).status_code == 403
    assert client.post(f"{API}/life-products", json=_product(product_type="fia"), headers=admin).status_code == 422
    no_illus = client.post(f"{API}/life-products", json=_product(code="UL-X", product_type="ul"), headers=admin)
    assert no_illus.status_code == 422 and "illustration_version" in no_illus.text
    assert client.post(f"{API}/life-products", json=_product(code="bad code"), headers=admin).status_code == 422

    created = client.post(f"{API}/life-products", json=_product(), headers=admin)
    assert created.status_code == 201 and created.json()["version"] == 1
    assert client.post(f"{API}/life-products", json=_product(), headers=admin).status_code == 409  # same code

    revised = client.put(f"{API}/life-products/WL-TEST", json={**_product(name="Whole Life Test 2 (fictional)")},
                         headers=admin)
    assert revised.status_code == 200 and revised.json()["version"] == 2
    assert client.put(f"{API}/life-products/WL-TEST", json=_product(name="Whole Life Test 2 (fictional)"),
                      headers=admin).status_code == 409  # nothing changed
    listed = [(p["code"], p["version"]) for p in client.get(f"{API}/life-products", headers=admin).json()]
    assert ("WL-TEST", 2) in listed and ("WL-TEST", 1) not in listed
    history = client.get(f"{API}/life-products", params={"include_retired": True}, headers=admin).json()
    assert {(p["version"], p["status"]) for p in history if p["code"] == "WL-TEST"} == {(1, "retired"), (2, "active")}

    assert client.post(f"{API}/life-products/WL-TEST/retire", headers=admin).status_code == 200
    assert "WL-TEST" not in [p["code"] for p in client.get(f"{API}/life-products", headers=admin).json()]
    actions = [e.action for e in audit.list_events(db, _tenant(db, "summit"))]
    assert {"platform.life_product.created", "platform.life_product.revised",
            "platform.life_product.retired"} <= set(actions)


def _tenant(db, slug):
    from app.modules.identity.models import Tenant

    return db.scalar(select(Tenant.id).where(Tenant.slug == slug))


# ---------------------------------------------------------------- new case (AC-03)


def test_advisor_starts_a_case_from_an_active_product(client, db):
    out = _new_case(client)
    assert out["created"] and out["product_code"] == "TERM-20" and out["product_version"] == 1
    case = client.get(f"{LIFE}/cases/{out['case_id']}", headers=lax("summit_advisor")).json()
    assert case["case_number"] == out["case_number"] and case["status"] == "draft"
    assert case["product_name"] == "Level Term 20 (fictional)" and case["product_type"] == "term_life"
    assert db.scalar(select(LifeCaseOrigin).where(LifeCaseOrigin.case_id == out["case_id"])).product_code == "TERM-20"


def test_repeated_create_returns_the_same_case(client):
    key = {"Idempotency-Key": "life-new-1"}
    first = client.post(f"{API}/life-cases", json={"product_code": "TERM-20"}, headers=lax("summit_advisor", **key))
    again = client.post(f"{API}/life-cases", json={"product_code": "TERM-20"}, headers=lax("summit_advisor", **key))
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["case_id"] == first.json()["case_id"]


def test_only_active_catalogue_products_and_lifeannx_create_rules(client):
    assert client.post(f"{API}/life-cases", json={"product_code": "NOPE"},
                       headers=lax("summit_advisor")).status_code == 422
    client.post(f"{API}/life-products/TERM-30/retire", headers=lax("summit_admin"))
    assert client.post(f"{API}/life-cases", json={"product_code": "TERM-30"},
                       headers=lax("summit_advisor")).status_code == 422
    # LifeAnnx's own rules: a reviewer cannot create cases; anyone who is not the advisor names the advisor.
    assert client.post(f"{API}/life-cases", json={"product_code": "TERM-20"},
                       headers=lax("summit_reviewer")).status_code == 403
    for who in ("summit_cm", "summit_admin"):  # administrators hold every permission (2026-10-28)
        assert client.post(f"{API}/life-cases", json={"product_code": "TERM-20"},
                           headers=lax(who)).status_code == 422
    advisors = client.get(f"{API}/life-advisors", headers=lax("summit_cm")).json()
    assert [a["name"] for a in advisors] == ["Alex Rivera", "Jordan Lee"]
    assert _new_case(client, "summit_cm", advisor_user_id=advisors[1]["id"])["created"]
    assert _new_case(client, "summit_admin", advisor_user_id=advisors[0]["id"])["created"]


def test_illustrated_product_carries_its_illustration_version(client):
    out = _new_case(client, code="IUL-SUMMIT")
    case = client.get(f"{LIFE}/cases/{out['case_id']}", headers=lax("summit_advisor")).json()
    assert case["app_data"]["product"] == {"current_illustration_version": "2026.2"}


# ---------------------------------------------------------------- guided capture (FR-007, BR-05)


def test_sections_are_checked_for_formats_and_saved_through_lifeannx(client):
    case_id = _new_case(client)["case_id"]
    bad = _save(client, case_id, "insured", {"name": "Dana", "state": "ZZ", "email": "nope", "dob": "2999-01-01"})
    assert bad.status_code == 422
    assert set(bad.json()["error"]["details"]["fields"]) == {"state", "email", "dob"}
    assert _save(client, case_id, "insured", {"name": "Dana", "ssn": "999-00-0000"}).status_code == 422  # not taken
    assert _save(client, case_id, "nonsense", {}).status_code == 422

    ok = _save(client, case_id, "insured", {"name": "Dana Whitfield", "dob": "1980-03-15", "state": "oh"}, version=1)
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["app_data"]["insured"] == {"name": "Dana Whitfield", "dob": "1980-03-15", "state": "OH"}
    assert body["data_version"] == 2 and body["origin"] == {"product_code": "TERM-20", "product_version": 1}
    stale = _save(client, case_id, "insured", {"name": "Someone Else"}, version=1)
    assert stale.status_code == 409  # EC-08: changed since version 1


def test_case_scope_status_and_line_of_business_are_respected(client, db, seed):
    other = _new_case(client, "summit_advisor2")["case_id"]
    assert _save(client, other, "insured", {"name": "X"}).status_code == 404  # another advisor's case
    legacy = next(c["id"] for c in client.get(f"{LIFE}/cases", headers=lax("summit_cm")).json()
                  if c["case_number"] == "AN-2088")
    assert _save(client, legacy, "insured", {"name": "X"}, who="summit_cm").status_code == 409  # annuity legacy


def test_a_fully_captured_case_passes_the_lifeannx_readiness_check(client):
    case_id = _new_case(client)["case_id"]
    sections = {
        "insured": {"name": "Dana Whitfield", "dob": "1980-03-15", "stated_age": 46, "state": "OH"},
        "owner": {"same_as_insured": True},
        "application": {"signed_date": "2026-10-20", "face_amount": 750000, "term_years": 20},
        "beneficiaries": {"primary": [{"name": "Chris Whitfield", "relationship": "spouse", "share_pct": 60},
                                      {"name": "Sam Whitfield", "relationship": "child", "share_pct": 40}]},
        "health": {"questions": [{"id": "H1", "text": "Tobacco or nicotine use in the last 12 months?",
                                  "answer": "No"},
                                 {"id": "H4", "text": "Treated for a heart condition in the last 10 years?",
                                  "answer": "Yes", "details": "Stent in 2019; cleared by cardiologist."}]},
        "producer": {"npn": "90000001", "appointed": True},
        "replacement": {"is_replacement": False},
        "payment": {"method": "eft"},
        "signatures": {"agent": True, "insured": True, "owner": True},
        "forms": {"hipaa_authorization": True, "eft_authorization": True},
    }
    for name, value in sections.items():
        assert _save(client, case_id, name, value).status_code == 200, name
    run = client.post(f"{LIFE}/cases/{case_id}/readiness-checks", headers=lax("summit_advisor"))
    assert run.status_code == 201, run.text
    blockers = [f["rule_code"] for f in run.json()["findings"] if f["severity"] == "blocker"]
    assert blockers == []
