"""Increment 6: validation, documents and attachments (LA-VAL-01…08; LA-DOC-01…04; US-05, US-17; BR-VAL-01…07;
AC-VAL-02/03/05a/09; PD-05, PD-08, PD-12, PD-23)."""

from datetime import timedelta

import pytest

from annx.tests.conftest import auth
from annx.transactions.models import Transaction, TxStatus
from annx.validation import pdf
from app.core.db import utcnow
from app.modules.audit import service as audit

API = "/api/annx/v1"
TODAY = utcnow().date()
LOW = {"RISK_TOLERANCE": "aggressive", "TIME_HORIZON": "over_7", "LIQUID_SHARE": "under_25", "IS_REPLACEMENT": "no"}
PDF = pdf.build("Synthetic attachment", [("p", "test")])


def _sob(client, who="rep"):
    return {r["owner_name"]: r for r in client.get(f"{API}/transactions", headers=auth(who)).json()}


def _state(client, tx_id, who="rep"):
    r = client.get(f"{API}/transactions/{tx_id}/validation", headers=auth(who))
    assert r.status_code == 200, r.text
    return r.json()


def _validate(client, tx_id, who="rep"):
    r = client.post(f"{API}/transactions/{tx_id}/validate", headers=auth(who))
    assert r.status_code == 200, r.text
    return r.json()


def _save(client, tx_id, section, value, who="rep"):
    r = client.patch(f"{API}/transactions/{tx_id}", json={"section": section, "value": value}, headers=auth(who))
    assert r.status_code == 200, r.text
    return r.json()


def _complete(client, product="EAC-FIA-7", state="CA", **over):
    """A new application with every section filled correctly; `over` replaces whole sections."""
    tx = client.post(f"{API}/transactions", json={"state": state, "carrier_code": "EAC01", "product_code": product},
                     headers=auth("rep")).json()
    allocs = [{"code": a["code"], "percent": 100 if i == 0 else 0} for i, a in enumerate(tx["product"]["allocations"])]
    sections = {
        "plan": {"plan_type": "non_qualified", "owner_type": "individual"},
        "parties": {"owner": {"first_name": "Test", "last_name": "Client", "dob": "1965-06-15", "tax_id_last4": "1234",
                              "state": state},
                    "beneficiaries": [{"name": "Pat Client", "relationship": "spouse", "kind": "primary",
                                       "percent": 100}]},
        "payments": {"premium": 50000, "method": "check", "is_replacement": False},
        "allocations": {"allocations": allocs, "programs": []},
        "payout": {"payout_option": "none_deferred"},
        "authorizations": {"e_signature": True, "disclosure_acknowledged": True, "signed_date": TODAY.isoformat()},
        "questions": {"answers": LOW},
        **over,
    }
    for name, value in sections.items():
        _save(client, tx["id"], name, value)
    client.post(f"{API}/transactions/{tx['id']}/attachments", files={"file": ("id.pdf", PDF, "application/pdf")},
                data={"requirement": "CLIENT_ID"}, headers=auth("rep"))
    return tx["id"]


def _codes(items):
    return [i["code"] for i in items]


# ---------------------------------------------------------------- seeded results


def test_seeded_validation_and_documents(client):
    maria = _state(client, _sob(client)["Maria Delgado"]["id"])
    assert maria["latest"]["passed"] and maria["can_submit"] and maria["latest"]["suitability_score"] == 3
    assert sorted(d["kind"] for d in maria["documents"] if d["current"]) == [
        "application", "disclosure", "suitability", "transaction_detail"]
    henry = _state(client, _sob(client)["Henry Osei"]["id"])
    assert not henry["latest"]["passed"] and not henry["can_submit"]
    assert henry["submit_blocked_because"].startswith("validation found")
    assert henry["documents"] == []  # BR-VAL-06: documents only on a pass
    for e in henry["latest"]["errors"]:  # BR-VAL-02 / AC-VAL-02
        assert e["code"] and e["source"] and e["message"] and e["section"] == e["field"].split(".")[0]
    assert "PROD-AGE-MAX" in henry["latest"]["review"]["skipped_carrier_rules"]  # no signature date yet
    assert "APP-REQ-AUTHORIZATIONS-SIGNED_DATE" in _codes(henry["latest"]["errors"])


def test_documents_are_pdfs(client):
    docs = _state(client, _sob(client)["Maria Delgado"]["id"])["documents"]
    for d in docs:
        r = client.get(f"{API}/documents/{d['id']}", headers=auth("rep"))
        assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
        assert r.content.startswith(b"%PDF-1.4") and r.content.rstrip().endswith(b"%%EOF")
        assert r.headers["x-content-sha256"] == d["sha256"]
        assert b"Maria Delgado" in r.content and b"synthetic data" in r.content
    assert client.get(f"{API}/documents/{docs[0]['id']}", headers=auth("rep2")).status_code == 404


# ---------------------------------------------------------------- results (LA-VAL-01…06)


def test_complete_application_passes(client):
    s = _validate(client, _complete(client))
    assert s["latest"]["passed"] and s["latest"]["errors"] == [] and s["latest"]["warnings"] == []
    assert s["can_submit"] and not s["latest"]["review_required"]


def test_sources_in_order_with_fields(client):
    """BR-VAL-01: application, carrier rules, firm restrictions, suitability."""
    tx_id = _complete(client, "EAC-FIA-10",
                      plan={"plan_type": "sep_ira", "owner_type": "individual"},
                      parties={"owner": {"first_name": "Old", "last_name": "Client",
                                         "dob": (TODAY - timedelta(days=365 * 82)).isoformat(),
                                         "tax_id_last4": "1234", "state": "CA"},
                               "beneficiaries": [{"name": "X", "relationship": "child", "percent": 100}]},
                      payments={"premium": 20000, "method": "check", "is_replacement": False},
                      questions={"answers": {**LOW, "SENIOR_REVIEW": "yes"}})  # asked from age 75
    s = _validate(client, tx_id)["latest"]
    sources = [e["source"] for e in s["errors"]]
    assert sources == sorted(sources, key=["application", "carrier_profile", "firm_restriction", "suitability"].index)
    by_code = {e["code"]: e for e in s["errors"]}
    assert by_code["PROD-AGE-MAX"]["field"] == "parties.owner.dob"
    assert by_code["PROD-PREM-MIN"]["field"] == "payments.premium"
    assert by_code["RST-AGES"]["message"].startswith("owner age 81") or by_code["RST-AGES"]["message"].startswith(
        "owner age 82")
    assert by_code["RST-PLAN"]["field"] == "plan.plan_type"
    assert not s["passed"]  # missing required entries are refused before validation (test_required_fields)


def test_warnings_do_not_block(client):
    """AC-VAL-03: only warnings → Submit available."""
    s = _validate(client, _complete(client, questions={"answers": {**LOW, "TIME_HORIZON": "under_3"}}))
    assert s["latest"]["passed"] and s["can_submit"]
    assert _codes(s["latest"]["warnings"]) == ["SUIT-TIME_HORIZON-WARN"]


def test_auto_fail_marks_review_required(client):
    """AC-VAL-05a; replacement brings its own required entries and attachment."""
    answers = {**LOW, "IS_REPLACEMENT": "yes", "SURRENDER_CHARGE": "yes"}
    tx_id = _complete(client, questions={"answers": answers},
                      payments={"premium": 50000, "method": "check", "is_replacement": True})
    refused = client.post(f"{API}/transactions/{tx_id}/validate", headers=auth("rep"))
    assert refused.status_code == 422  # Validate waits for the replacement's required entries
    assert _codes(refused.json()["error"]["details"]["missing"]) == ["APP-EXCHANGE-DETAILS", "APP-REPLACEMENT-NOTICE"]
    _save(client, tx_id, "payments", {"premium": 50000, "method": "check", "is_replacement": True,
                                      "exchanges": [{"company": "Old Life", "policy_number": "P-1"}]})
    _save(client, tx_id, "authorizations", {"disclosure_acknowledged": True, "replacement_notice_signed": True,
                                            "signed_date": TODAY.isoformat()})
    s = _validate(client, tx_id)
    run = s["latest"]
    assert run["passed"] and run["review_required"] and s["can_submit"]
    assert run["review"]["stop"]["name"] == "Principal suitability review"
    assert set(_codes(run["warnings"])) == {"SUIT-SURRENDER_CHARGE-AUTOFAIL", "ATT-REPLACEMENT_FORM"}


def test_threshold_routes_to_review(client):
    answers = {**LOW, "RISK_TOLERANCE": "conservative", "TIME_HORIZON": "3_to_7", "LIQUID_SHARE": "25_to_50"}
    run = _validate(client, _complete(client, questions={"answers": answers}))["latest"]
    assert run["suitability_score"] == 7 and run["review_required"]
    assert run["review"]["reasons"] == ["Investor profile scored 7, above its threshold of 5"]


def test_future_restriction_not_applied(client):
    """PD-12: a restriction effective tomorrow does not apply to today's validation."""
    tomorrow = (TODAY + timedelta(days=1)).isoformat()
    r = client.post(f"{API}/restrictions", headers=auth("compliance"), json={
        "name": "Owner under 50 from tomorrow", "level": "cross_product", "restriction_type": "ages",
        "values": {"party": "owner", "max": 50}, "effective_date": tomorrow})
    assert r.status_code == 201
    assert _validate(client, _complete(client))["latest"]["passed"]


def test_determinism(client):
    """AC-VAL-09 / BR-VAL-05."""
    tx_id = _complete(client, questions={"answers": {**LOW, "RISK_TOLERANCE": "moderate"}},
                      payments={"premium": 1000, "method": "check", "is_replacement": False})
    a, b = _validate(client, tx_id)["latest"], _validate(client, tx_id)["latest"]
    assert a["errors"]  # a premium below the product minimum
    for key in ("passed", "errors", "warnings", "suitability_score", "review_required", "review", "rule_versions",
                "facts_hash"):
        assert a[key] == b[key]
    history = client.get(f"{API}/transactions/{tx_id}/validations", headers=auth("rep")).json()
    assert len(history) == 2 and history[0]["actor_name"] == "Alex Rivera"  # LA-VAL-08


def test_change_after_validation_needs_revalidation(client):
    """PD-05: Submit needs a pass of the current data; documents of an older version are not current."""
    tx_id = _complete(client)
    assert _validate(client, tx_id)["can_submit"]
    _save(client, tx_id, "payout", {"payout_option": "none_deferred", "annuity_date": "2040-01-01"})
    s = _state(client, tx_id)
    assert not s["can_submit"] and "changed since it was validated" in s["submit_blocked_because"]
    assert all(not d["current"] for d in s["documents"])
    s = _validate(client, tx_id)
    assert s["can_submit"] and sum(d["current"] for d in s["documents"]) == 4 and len(s["documents"]) == 8


def test_validate_permissions_and_status(client, db):
    tx_id = _sob(client)["Maria Delgado"]["id"]
    assert client.post(f"{API}/transactions/{tx_id}/validate", headers=auth("ops")).status_code == 403
    assert client.post(f"{API}/transactions/{tx_id}/validate", headers=auth("firm_admin")).status_code == 403
    assert client.post(f"{API}/transactions/{tx_id}/validate", headers=auth("rep2")).status_code == 404
    db.get(Transaction, tx_id).status = TxStatus.SUBMITTED
    db.commit()
    assert client.post(f"{API}/transactions/{tx_id}/validate", headers=auth("rep")).status_code == 409
    assert _state(client, tx_id, "ops")["latest"]["passed"]  # in scope, can read


# ---------------------------------------------------------------- attachments (LA-DOC-04, PD-08)


def _attach(client, tx_id, requirement=None, content=PDF, ctype="application/pdf", who="rep"):
    data = {"requirement": requirement} if requirement else {}
    return client.post(f"{API}/transactions/{tx_id}/attachments", files={"file": ("f", content, ctype)}, data=data,
                       headers=auth(who))


def test_attachment_requirements_and_completion(client):
    tx_id = _complete(client, plan={"plan_type": "non_qualified", "owner_type": "trust"},
                      payments={"premium": 50000, "method": "exchange_1035", "is_replacement": False,
                                "exchanges": [{"company": "Old Life", "policy_number": "P-9"}]})
    a = client.get(f"{API}/transactions/{tx_id}/attachments", headers=auth("rep")).json()
    assert {(r["code"], r["complete"]) for r in a["requirements"]} == {
        ("CLIENT_ID", True), ("TRANSFER_PAPERWORK", False), ("TRUST_CERTIFICATE", False)}
    run = _validate(client, tx_id)["latest"]
    assert run["passed"] and set(_codes(run["warnings"])) == {"ATT-TRANSFER_PAPERWORK", "ATT-TRUST_CERTIFICATE"}
    r = _attach(client, tx_id, "TRUST_CERTIFICATE")
    assert r.status_code == 201
    assert {x["code"]: x["complete"] for x in r.json()["requirements"]}["TRUST_CERTIFICATE"]
    att = next(x for x in r.json()["attachments"] if x["requirement"] == "TRUST_CERTIFICATE")
    assert client.get(f"{API}/attachments/{att['id']}", headers=auth("rep")).content == PDF
    r = client.delete(f"{API}/attachments/{att['id']}", headers=auth("rep"))
    assert not {x["code"]: x["complete"] for x in r.json()["requirements"]}["TRUST_CERTIFICATE"]
    assert client.get(f"{API}/attachments/{att['id']}", headers=auth("rep")).status_code == 404


@pytest.mark.parametrize(("requirement", "content", "ctype", "message"), [
    (None, b"hello", "text/plain", "PDF, PNG or JPEG"),
    (None, b"not really a pdf", "application/pdf", "does not match"),
    (None, b"", "application/pdf", "empty"),
    ("TRUST_CERTIFICATE", PDF, "application/pdf", "does not need"),
])
def test_attachment_checks(client, requirement, content, ctype, message):
    tx_id = _sob(client)["Henry Osei"]["id"]
    r = _attach(client, tx_id, requirement, content, ctype)
    assert r.status_code == 422 and message in r.json()["error"]["message"]


def test_attachment_permissions(client, db):
    tx_id = _sob(client)["Henry Osei"]["id"]
    assert _attach(client, tx_id, who="ops").status_code == 403
    assert _attach(client, tx_id, who="rep2").status_code == 404
    assert _attach(client, tx_id, content=PDF + b"x" * (5 * 1024 * 1024)).status_code == 422
    db.get(Transaction, tx_id).status = TxStatus.SUBMITTED
    db.commit()
    assert _attach(client, tx_id).status_code == 409


def test_timeline_and_audit(client, db, seed):
    tx_id = _complete(client)
    _validate(client, tx_id)
    events = client.get(f"{API}/transactions/{tx_id}/timeline", headers=auth("rep")).json()
    assert [e["kind"] for e in events][-2:] == ["attachment_added", "validated"]
    assert events[-1]["detail"]["passed"] is True and len(events[-1]["detail"]["documents"]) == 4
    assert audit.verify_chain(db, seed.tenants["annx-summit"].id).ok


def test_pdf_writer_pages_and_escaping():
    content = pdf.build("Title (with) \\ chars – “quotes”", [("p", "word " * 2000)])
    assert content.count(b"/Type /Page ") > 1 and b"\\(with\\)" in content and b"%%EOF" in content
