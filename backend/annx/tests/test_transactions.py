"""Increment 5: application wizard and Status of Business (LA-TXN-01…06, -08; LA-SOB-01…03; US-03, US-04;
BR-TXN-01…05; EX-12)."""

from datetime import timedelta

import pytest

from annx.tests.conftest import auth
from annx.transactions.models import Transaction, TxStatus
from app.core.db import utcnow
from app.modules.audit import service as audit

API = "/api/annx/v1"


def _sob(client, who="rep", **params):
    r = client.get(f"{API}/transactions", params=params, headers=auth(who))
    assert r.status_code == 200, r.text
    return r.json()


def _owners(rows):
    return sorted(r["owner_name"] for r in rows)


def _new(client, who="rep", state="CA", product="EAC-FIA-7", **headers):
    return client.post(f"{API}/transactions", json={"state": state, "carrier_code": "EAC01", "product_code": product},
                       headers={**auth(who), **headers})


def _save(client, tx_id, section, value, who="rep", **extra):
    return client.patch(f"{API}/transactions/{tx_id}", json={"section": section, "value": value, **extra},
                        headers=auth(who))


def _find(client, owner, who="rep"):
    return next(r for r in _sob(client, who) if r["owner_name"] == owner)


# ---------------------------------------------------------------- Status of Business scope (US-03, AC-SOB-01)


def test_scope_follows_the_hierarchy(client):
    boston = ["Evelyn Park", "Henry Osei", "Maria Delgado"]
    assert _owners(_sob(client, "rep")) == boston
    assert _owners(_sob(client, "rep2")) == ["Grace Whitfield"]  # Denver
    assert _owners(_sob(client, "ops")) == boston  # Eastern Region covers Boston
    assert _owners(_sob(client, "firm_admin")) == ["Evelyn Park", "Grace Whitfield", "Henry Osei", "Maria Delgado"]
    assert _sob(client, "harbor_rep") == []
    assert client.get(f"{API}/transactions", headers=auth("product_admin")).status_code == 403
    assert client.get(f"{API}/transactions", headers=auth("carrier_analyst")).status_code == 403


def test_filters_and_sorting(client, seed):
    assert _owners(_sob(client, q="delg")) == ["Maria Delgado"]
    assert _owners(_sob(client, q="myga")) == ["Evelyn Park", "Henry Osei"]
    deleted = _sob(client, status=["deleted"])
    assert [r["status"] for r in deleted] == ["deleted"] and deleted[0]["carrier_product_code"] == "EAC-FIA-10"
    assert len(_sob(client, status=["pending", "deleted"])) == 3
    jordan = seed.users["annx_dev_rep2"].id
    assert _owners(_sob(client, "firm_admin", rep=jordan)) == ["Grace Whitfield"]
    today = utcnow().date()
    assert len(_sob(client, **{"from": today.isoformat(), "to": today.isoformat()})) == 3
    assert _sob(client, **{"from": (today + timedelta(days=1)).isoformat()}) == []
    by_owner = _sob(client, "firm_admin", sort="owner", order="asc")
    assert [r["owner_name"] for r in by_owner] == ["Evelyn Park", "Grace Whitfield", "Henry Osei", "Maria Delgado"]
    by_premium = _sob(client, "firm_admin", sort="premium", order="desc")
    assert [r["premium"] for r in by_premium][:2] == [220000, 150000]
    assert client.get(f"{API}/transactions", params={"sort": "ssn"}, headers=auth("rep")).status_code == 422


def test_actions_follow_role_and_status(client):
    """LA-SOB-02."""
    assert _find(client, "Maria Delgado")["actions"] == ["view", "edit", "delete", "validate", "attach", "submit"]
    assert _find(client, "Maria Delgado", "ops")["actions"] == ["view"]
    assert _find(client, "Maria Delgado", "firm_admin")["actions"] == ["view"]


def test_out_of_scope_transaction_looks_missing(client):
    tx = _find(client, "Maria Delgado")
    assert client.get(f"{API}/transactions/{tx['id']}", headers=auth("rep2")).status_code == 404
    assert _save(client, tx["id"], "plan", {"plan_type": "roth_ira"}, who="rep2").status_code == 404
    assert client.delete(f"{API}/transactions/{tx['id']}", headers=auth("harbor_rep")).status_code == 404


# ---------------------------------------------------------------- create (US-04, BR-TXN-01)


def test_create_offered_product(client):
    r = _new(client)
    assert r.status_code == 201, r.text
    tx = r.json()
    assert tx["status"] == "pending" and tx["product_version"] == "2026.1"
    assert tx["business_unit_name"] == "Boston Branch"
    assert tx["data"]["producers"]["producers"] == [{"name": "Alex Rivera", "rep_code": None,
                                                     "user_id": tx["rep_user_id"], "split_percent": 100.0}]
    assert [s["id"] for s in tx["sections"]] == ["plan", "features", "parties", "payments", "allocations", "payout",
                                                 "authorizations", "questions", "producers"]
    assert tx["product"]["riders"] == ["Enhanced death benefit (fictional)"]
    events = client.get(f"{API}/transactions/{tx['id']}/timeline", headers=auth("rep")).json()
    assert [(e["kind"], e["actor_name"]) for e in events] == [("created", "Alex Rivera")]


@pytest.mark.parametrize(("who", "state", "product", "message"), [
    ("rep", "NY", "EAC-FIA-7", "the carrier does not offer it in NY"),
    ("rep", "MT", "EAC-FIA-7", "not available in MT"),
    ("rep2", "CO", "EAC-MYGA-5", "not switched on for Denver Branch"),
    ("rep", "CA", "EAC-FIA-7B", "not available to your firm"),
])
def test_create_refuses_products_not_offered(client, who, state, product, message):
    r = _new(client, who, state, product)
    assert r.status_code == 422 and message in r.json()["error"]["message"]


def test_create_checks(client):
    r = client.post(f"{API}/transactions", json={"state": "CA", "carrier_code": "EAC01", "product_code": "EAC-FIA-7",
                                                 "transaction_type": "subsequent_premium"}, headers=auth("rep"))
    assert r.status_code == 422 and "Phase 2" in r.json()["error"]["message"]
    assert _new(client, "firm_admin").status_code == 403
    assert _new(client, "carrier_analyst").status_code == 403


def test_idempotent_create(client):
    """EX-12: the same idempotency key creates one transaction."""
    first = _new(client, **{"Idempotency-Key": "wizard-abc-1"})
    again = _new(client, **{"Idempotency-Key": "wizard-abc-1"})
    assert first.status_code == 201 and again.status_code == 200 and again.json()["id"] == first.json()["id"]
    assert _new(client, "rep2", "CO", "EAC-FIA-10", **{"Idempotency-Key": "wizard-abc-1"}).status_code == 409


# ---------------------------------------------------------------- save progress (LA-TXN-08)


def test_save_sections(client):
    tx = _new(client).json()
    r = _save(client, tx["id"], "parties", {"owner": {"first_name": "Ana", "last_name": "Ruiz", "dob": "1960-02-02"}})
    assert r.status_code == 200, r.text
    saved = r.json()
    assert saved["data_version"] == 2 and saved["last_section"] == "parties" and saved["owner_name"] == "Ana Ruiz"
    assert saved["data"]["parties"]["annuitant_same_as_owner"] is True  # canonical form with defaults
    assert next(s for s in saved["sections"] if s["id"] == "parties")["saved"] is True
    assert _save(client, tx["id"], "parties", saved["data"]["parties"]).json()["data_version"] == 2  # no change
    r = _save(client, tx["id"], "payments", {"premium": 50000, "method": "wire"})
    assert r.json()["premium"] == 50000 and r.json()["data_version"] == 3
    events = client.get(f"{API}/transactions/{tx['id']}/timeline", headers=auth("rep")).json()
    assert [(e["kind"], e["detail"].get("section")) for e in events] == [
        ("created", None), ("saved", "parties"), ("saved", "payments")]


@pytest.mark.parametrize(("section", "value", "field"), [
    ("plan", {"plan_type": "401k"}, "plan.plan_type"),
    ("parties", {"owner": {"dob": "12/31/1960"}}, "parties.owner.dob"),
    ("parties", {"owner": {"tax_id_last4": "123456789"}}, "parties.owner.tax_id_last4"),
    ("payments", {"premium": -5}, "payments.premium"),
    ("allocations", {"allocations": [{"code": "FIXED", "percent": 120}]}, "allocations.allocations.0.percent"),
    ("payout", {"surprise": True}, "payout.surprise"),
])
def test_save_refuses_bad_shapes(client, section, value, field):
    tx = _new(client).json()
    r = _save(client, tx["id"], section, value)
    assert r.status_code == 422
    assert field in [e["field"] for e in r.json()["error"]["details"]["errors"]]


def test_save_checks_product_codes_and_versions(client):
    tx = _new(client).json()
    r = _save(client, tx["id"], "features", {"riders": ["Long-term care (fictional)"]})
    assert r.status_code == 422 and "riders not offered" in r.json()["error"]["message"]
    r = _save(client, tx["id"], "allocations", {"allocations": [{"code": "FIXED-5", "percent": 100}]})
    assert r.status_code == 422 and "allocations not offered" in r.json()["error"]["message"]
    assert _save(client, tx["id"], "unknown", {}).status_code == 422
    assert _save(client, tx["id"], "plan", {"plan_type": "roth_ira"}, expected_version=1).status_code == 200
    r = _save(client, tx["id"], "plan", {"plan_type": "sep_ira"}, expected_version=1)
    assert r.status_code == 409 and r.json()["error"]["details"]["data_version"] == 2


# ---------------------------------------------------------------- lock and delete (BR-TXN-02…04)


def test_submitted_transaction_is_locked(client, db):
    """AC-SOB-02 / AC-TXN-05 (submission itself arrives in increment 7)."""
    tx = _find(client, "Maria Delgado")
    row = db.get(Transaction, tx["id"])
    row.status = TxStatus.SUBMITTED
    db.commit()
    assert _find(client, "Maria Delgado")["actions"] == ["view"]
    r = _save(client, tx["id"], "plan", {"plan_type": "roth_ira"})
    assert r.status_code == 409 and "cannot be edited" in r.json()["error"]["message"]
    assert client.delete(f"{API}/transactions/{tx['id']}", headers=auth("rep")).status_code == 409


def test_delete_pending(client):
    tx = _find(client, "Henry Osei")
    r = client.delete(f"{API}/transactions/{tx['id']}", headers=auth("rep"))
    assert r.status_code == 200 and r.json()["status"] == "deleted" and r.json()["actions"] == ["view"]
    assert "Henry Osei" not in _owners(_sob(client))
    assert client.delete(f"{API}/transactions/{tx['id']}", headers=auth("rep")).status_code == 409
    assert _save(client, tx["id"], "plan", {"plan_type": "roth_ira"}).status_code == 409
    assert client.delete(f"{API}/transactions/{_find(client, 'Maria Delgado')['id']}",
                         headers=auth("ops")).status_code == 403


# ---------------------------------------------------------------- client questions (LA-TXN-03)


def _questions(client, tx_id):
    r = client.get(f"{API}/transactions/{tx_id}/questions", headers=auth("rep"))
    assert r.status_code == 200, r.text
    return {q["code"]: q for q in r.json()["questions"]}, r.json()["facts"]


def test_questions_shown_from_transaction_facts_and_answers(client):
    henry = _find(client, "Henry Osei")  # born 1949: 75 or older
    qs, facts = _questions(client, henry["id"])
    assert facts["owner.age"] >= 75 and facts["product.type"] == "myga" and facts["state"] == "TX"
    assert qs["SENIOR_REVIEW"]["shown"] and qs["SENIOR_REVIEW"]["required"]
    maria = _find(client, "Maria Delgado")  # born 1958
    qs, _ = _questions(client, maria["id"])
    assert not qs["SENIOR_REVIEW"]["shown"] and not qs["SURRENDER_CHARGE"]["shown"]
    assert _save(client, maria["id"], "questions", {"answers": {"IS_REPLACEMENT": "yes"}}).status_code == 200
    qs, _ = _questions(client, maria["id"])
    assert qs["SURRENDER_CHARGE"]["shown"] and qs["SURRENDER_CHARGE"]["required"]
    assert qs["SURRENDER_CHARGE"]["group"] == "Replacement"


# ---------------------------------------------------------------- column settings (LA-SOB-03)


def test_column_settings_persist_per_user(client):
    key = f"{API}/me/settings/status_of_business.columns"
    assert client.get(key, headers=auth("rep")).json()["value"] is None
    value = {"columns": ["owner", "product", "status"]}
    assert client.put(key, json=value, headers=auth("rep")).json()["value"] == value
    assert client.get(key, headers=auth("rep")).json()["value"] == value
    assert client.get(key, headers=auth("rep2")).json()["value"] is None
    assert client.put(f"{API}/me/settings/anything", json={}, headers=auth("rep")).status_code == 422


def test_audit_chain(client, db, seed):
    tx = _new(client).json()
    _save(client, tx["id"], "plan", {"plan_type": "roth_ira"})
    client.delete(f"{API}/transactions/{tx['id']}", headers=auth("rep"))
    assert audit.verify_chain(db, seed.tenants["annx-summit"].id).ok
