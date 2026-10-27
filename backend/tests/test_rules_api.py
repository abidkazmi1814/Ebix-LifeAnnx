import copy

from sqlalchemy import select

from app.modules.audit.models import AuditEvent
from app.seed_data import EXPECTED_FINDINGS, NIGO_RULE_SET
from tests.conftest import auth

API = "/api/v1"


def _case_id(client, number, who="summit_cm"):
    rows = client.get(f"{API}/cases", params={"q": number}, headers=auth(who)).json()
    return next(r["id"] for r in rows if r["case_number"] == number)


def _check(client, number, who="summit_cm"):
    r = client.post(f"{API}/cases/{_case_id(client, number, who)}/readiness-checks", headers=auth(who))
    assert r.status_code == 201, r.text
    return r.json()


# ---------------------------------------------------------------- readiness


def test_readiness_api_matches_expected_codes(client):
    for number, who in [("LA-1042", "summit_advisor"), ("AN-2088", "summit_advisor2"), ("LA-1055", "summit_cm"),
                        ("HV-3001", "harbor_cm")]:
        run = _check(client, number, who)
        codes = {sev: sorted(f["rule_code"] for f in run["findings"] if f["severity"] == sev)
                 for sev in ("blocker", "warning")}
        assert codes == EXPECTED_FINDINGS[number], number
        assert run["rule_sets"][0]["name"] == "NIGO core" and run["rule_sets"][0]["version"] == 1
        assert run["is_current"] is True
        for f in run["findings"]:
            assert f["rule_version"] == 1 and f["owner"] in ("advisor", "case_manager") and f["fix"]


def test_readiness_is_audited_and_on_timeline(client, db):
    run = _check(client, "AN-2088")
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "rules.run")).one()
    assert ev.payload["run_id"] == run["id"] and ev.payload["score"] == 40
    assert {f["code"] for f in ev.payload["findings"]} == {"ANN-TRAIN", "REPL-NOTICE", "SURR-ACK", "BI-RATIONALE"}
    timeline = client.get(f"{API}/cases/{run['case_id']}/timeline", headers=auth("summit_cm")).json()
    assert timeline[0]["source"] == "rules" and "score 40" in timeline[0]["summary"]


def test_same_input_same_hash_and_findings(client):
    a, b = _check(client, "LA-1042"), _check(client, "LA-1042")
    assert a["id"] != b["id"]
    assert a["input_hash"] == b["input_hash"] and a["findings"] == b["findings"] and a["score"] == b["score"]


def test_latest_and_staleness(client):
    la = _case_id(client, "LA-1055")
    assert client.get(f"{API}/cases/{la}/readiness-checks/latest", headers=auth("summit_cm")).status_code == 404
    _check(client, "LA-1055")
    client.patch(f"{API}/cases/{la}", json={"app_data": {"forms": {"hipaa_authorization": True,
                 "eft_authorization": True, "illustration_version": "2026.2"}}}, headers=auth("summit_advisor"))
    latest = client.get(f"{API}/cases/{la}/readiness-checks/latest", headers=auth("summit_cm")).json()
    assert latest["is_current"] is False
    fresh = _check(client, "LA-1055")
    assert fresh["findings"] == [] and fresh["score"] == 100


def test_readiness_scoping(client):
    an = _case_id(client, "AN-2088")
    assert client.post(f"{API}/cases/{an}/readiness-checks", headers=auth("summit_advisor")).status_code == 404
    assert client.post(f"{API}/cases/{an}/readiness-checks", headers=auth("harbor_admin")).status_code == 404


# ---------------------------------------------------------------- submit gate


def test_submit_blocked_for_open_blockers(client):
    la = _case_id(client, "LA-1042")
    r = client.post(f"{API}/cases/{la}/submit", json={}, headers=auth("summit_advisor"))
    assert r.status_code == 409
    assert sorted(r.json()["error"]["details"]["open_blockers"]) == EXPECTED_FINDINGS["LA-1042"]["blocker"]
    # Gate ran a fresh check automatically and kept it.
    latest = client.get(f"{API}/cases/{la}/readiness-checks/latest", headers=auth("summit_cm")).json()
    assert latest["trigger"] == "submit"


def test_override_permissions(client, db):
    la = _case_id(client, "LA-1042")
    body = {"override_reason": "Carrier underwriter approved exceptions by email 10/20"}
    assert client.post(f"{API}/cases/{la}/submit", json=body, headers=auth("summit_advisor")).status_code == 403
    assert client.post(f"{API}/cases/{la}/submit", json=body, headers=auth("summit_reviewer")).status_code == 403
    short = client.post(f"{API}/cases/{la}/submit", json={"override_reason": "ok"}, headers=auth("summit_cm"))
    assert short.status_code == 422
    r = client.post(f"{API}/cases/{la}/submit", json=body, headers=auth("summit_cm"))
    assert r.status_code == 200, r.text
    assert r.json()["overridden"] is True and r.json()["status"] == "submitted"
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "case.submitted_with_override")).one()
    assert ev.payload["override_reason"] == body["override_reason"]
    assert client.post(f"{API}/cases/{la}/submit", json=body, headers=auth("summit_cm")).status_code == 409


def test_warnings_do_not_block_submission(client):
    la = _case_id(client, "LA-1055")
    r = client.post(f"{API}/cases/{la}/submit", headers=auth("summit_advisor"))
    assert r.status_code == 200 and r.json()["overridden"] is False and r.json()["score"] == 94


def test_submit_reruns_when_case_changed(client):
    la = _case_id(client, "LA-1042")
    _check(client, "LA-1042")
    fixed = {
        "signatures": {"agent": True, "insured": True, "owner": True},
        "forms": {"hipaa_authorization": True, "eft_authorization": True},
        "insured": {"name": "Dana Whitfield", "dob": "1980-03-15", "stated_age": 46, "ssn": "999-01-2345",
                    "state": "OH"},
        "beneficiaries": {"primary": [{"name": "A", "share_pct": 60}, {"name": "B", "share_pct": 40}]},
        "health": {"questions": [{"id": "H4", "answer": "Yes", "details": "Stent 2019, Dr. Example"}]},
        "producer": {"npn": "90000001", "appointed": True},
    }
    client.patch(f"{API}/cases/{la}", json={"app_data": fixed}, headers=auth("summit_advisor"))
    r = client.post(f"{API}/cases/{la}/submit", headers=auth("summit_advisor"))
    assert r.status_code == 200, r.text
    assert r.json()["score"] == 100 and r.json()["overridden"] is False


# ---------------------------------------------------------------- tasks from findings


def test_tasks_from_findings_dedupe_via_api(client):
    run = _check(client, "LA-1042")
    path = f"{API}/cases/{run['case_id']}/tasks/from-findings"
    first = client.post(path, json={}, headers=auth("summit_cm")).json()
    assert len(first["created"]) == 6 and first["skipped_existing"] == []
    by_code = {t["rule_code"]: t for t in first["created"]}
    assert by_code["PROD-APPT"]["owner_role"] == "case_manager"
    second = client.post(path, json={"run_id": run["id"]}, headers=auth("summit_cm")).json()
    assert second["created"] == [] and len(second["skipped_existing"]) == 6
    tasks = client.get(f"{API}/cases/{run['case_id']}/tasks", headers=auth("summit_advisor")).json()
    assert len(tasks) == 6


# ---------------------------------------------------------------- rule sets and four-eyes


def _new_version():
    rs = copy.deepcopy(NIGO_RULE_SET)
    rs["rules"][8]["logic"] = {">=": [{"var": "derived.bi_rationale_words"}, 60]}
    return rs


def test_four_eyes_activation(client):
    r = client.post(f"{API}/rule-sets", json=_new_version(), headers=auth("summit_admin"))
    assert r.status_code == 201 and r.json()["version"] == 2 and r.json()["status"] == "draft"
    rs_id = r.json()["id"]
    r = client.post(f"{API}/rule-sets/{rs_id}/activate", headers=auth("summit_admin"))
    assert r.status_code == 403 and "four-eyes" in r.json()["error"]["message"]
    assert client.post(f"{API}/rule-sets/{rs_id}/activate", headers=auth("summit_cm")).status_code == 403
    assert client.post(f"{API}/rule-sets/{rs_id}/activate", headers=auth("harbor_admin2")).status_code == 404
    r = client.post(f"{API}/rule-sets/{rs_id}/activate", headers=auth("summit_admin2"))
    assert r.status_code == 200 and r.json()["status"] == "active"
    sets = {s["version"]: s["status"] for s in client.get(f"{API}/rule-sets", headers=auth("summit_cm")).json()}
    assert sets == {1: "retired", 2: "active"}
    assert client.post(f"{API}/rule-sets/{rs_id}/activate", headers=auth("summit_admin2")).status_code == 409
    run = _check(client, "AN-2088")
    assert run["rule_sets"][0]["version"] == 2
    assert all(f["rule_version"] == 2 for f in run["findings"])


def test_rule_set_api_rejects_unknown_operator(client):
    bad = copy.deepcopy(NIGO_RULE_SET)
    bad["rules"][0]["logic"] = {"regex": [{"var": "signatures.agent"}, "true"]}
    r = client.post(f"{API}/rule-sets", json=bad, headers=auth("summit_admin"))
    assert r.status_code == 422 and "unknown operator 'regex'" in r.text


def test_rule_set_permissions(client):
    assert client.post(f"{API}/rule-sets", json=_new_version(), headers=auth("summit_cm")).status_code == 403
    assert client.get(f"{API}/rule-sets", headers=auth("summit_advisor")).status_code == 403
    sets = client.get(f"{API}/rule-sets", headers=auth("summit_reviewer")).json()
    detail = client.get(f"{API}/rule-sets/{sets[0]['id']}", headers=auth("summit_reviewer")).json()
    assert len(detail["rules"]) == 12
    assert client.get(f"{API}/rule-sets/{sets[0]['id']}", headers=auth("harbor_reviewer")).status_code == 404
