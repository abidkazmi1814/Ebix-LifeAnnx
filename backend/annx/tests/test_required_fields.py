"""Required fields and the Validate gate (user decision 2026-10-28): the wizard marks required entries, reports what is
missing or invalid while the user types, and Validate waits until every required entry is there."""

from datetime import date

import pytest

from annx.tests.conftest import auth
from annx.tests.test_validation import LOW, _complete, _save
from annx.validation import engine

API = "/api/annx/v1"


def _new(client):
    tx = client.post(f"{API}/transactions", json={"state": "CA", "carrier_code": "EAC01", "product_code": "EAC-FIA-7"},
                     headers=auth("rep"))
    assert tx.status_code == 201, tx.text
    return tx.json()


def _report(client, tx_id, **draft):
    if draft:
        return client.post(f"{API}/transactions/{tx_id}/completeness", json=draft, headers=auth("rep")).json()
    return client.get(f"{API}/transactions/{tx_id}/completeness", headers=auth("rep")).json()


def test_a_new_application_lists_its_required_entries_and_what_is_missing(client):
    report = _report(client, _new(client)["id"])
    assert not report["complete"]
    for field in ("plan.plan_type", "parties.owner.tax_id_last4", "parties.owner.state", "parties.beneficiaries",
                  "allocations.allocations", "authorizations.disclosure_acknowledged", "authorizations.signed_date",
                  "producers.producers", "questions.answers.RISK_TOLERANCE"):
        assert field in report["required"], field
    codes = {m["code"] for m in report["missing"]}
    assert {"APP-REQ-PARTIES-OWNER-TAX_ID_LAST4", "APP-BEN-PRIMARY", "APP-ALLOC-TOTAL", "APP-DISCLOSURE",
            "SUIT-RISK_TOLERANCE-REQ"} <= codes
    assert "APP-PRODUCER" not in codes  # the rep is filled in as producer when the application starts


def test_validate_waits_for_every_required_entry_and_records_nothing(client):
    tx_id = _new(client)["id"]
    r = client.post(f"{API}/transactions/{tx_id}/validate", headers=auth("rep"))
    assert r.status_code == 422
    body = r.json()["error"]
    assert body["message"].startswith("Complete the required information first")
    assert {m["field"] for m in body["details"]["missing"]} >= {"parties.owner.tax_id_last4", "parties.owner.state"}
    assert client.get(f"{API}/transactions/{tx_id}/validations", headers=auth("rep")).json() == []


def test_a_draft_is_checked_without_saving_it(client):
    tx = _new(client)
    draft = {"producers": [{"name": "Alex Rivera", "split_percent": 150}]}
    report = _report(client, tx["id"], section="producers", value=draft)
    assert report["invalid"] == [{"code": "FORMAT", "source": "application",
                                  "field": "producers.producers.0.split_percent", "section": "producers",
                                  "message": "Input should be less than or equal to 100"}]
    half = _report(client, tx["id"], section="producers",
                   value={"producers": [{"name": "Alex Rivera", "split_percent": 60}]})
    assert "APP-SPLIT-TOTAL" in {m["code"] for m in half["missing"]} and half["invalid"] == []
    after = client.get(f"{API}/transactions/{tx['id']}", headers=auth("rep")).json()
    assert after["data_version"] == tx["data_version"]  # nothing saved


def test_a_complete_application_can_be_validated(client):
    tx_id = _complete(client)
    report = _report(client, tx_id)
    assert report["complete"] and report["missing"] == [] and report["invalid"] == []
    assert client.post(f"{API}/transactions/{tx_id}/validate", headers=auth("rep")).status_code == 200


def test_conditional_entries_become_required_with_their_trigger(client):
    tx_id = _complete(client)
    _save(client, tx_id, "payments", {"premium": 50000, "method": "check", "is_replacement": True})
    report = _report(client, tx_id)
    assert {"payments.exchanges", "authorizations.replacement_notice_signed"} <= set(report["required"])
    assert [m["code"] for m in report["missing"]] == ["APP-EXCHANGE-DETAILS", "APP-REPLACEMENT-NOTICE"]


SHAPES = [
    {},
    {"plan": {"owner_type": "joint"}},
    {"parties": {"annuitant_same_as_owner": False}},
    {"payments": {"is_replacement": True}},
    {"payments": {"method": "exchange_1035"}},
    {"payout": {"payout_option": "life_only"}},
    {"parties": {"beneficiaries": [{"kind": "primary", "percent": 50}]},
     "producers": {"producers": [{"name": "A", "split_percent": 10}]}},
]


@pytest.mark.parametrize("data", SHAPES)
@pytest.mark.parametrize("product", [{}, {"allocations": [{"code": "FIXED"}]}])
def test_required_fields_cover_every_completeness_rule(data, product):
    """Every entry `completeness` can report is marked required in the same situation (the two never drift apart)."""
    required = engine.required_fields(data, product)
    for finding in engine.completeness(data, product, date(2026, 10, 28)):
        assert any(finding["field"] == r or finding["field"].startswith(r + ".") for r in required), finding


def test_answers_complete_the_questions_step(client):
    tx_id = _complete(client, questions={"answers": {"RISK_TOLERANCE": "aggressive"}})
    missing = {m["field"] for m in _report(client, tx_id)["missing"]}
    assert "questions.answers.TIME_HORIZON" in missing
    _save(client, tx_id, "questions", {"answers": LOW})
    assert _report(client, tx_id)["complete"]
