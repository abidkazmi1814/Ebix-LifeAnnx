"""Increment 8: simulated transmission and reject import (LA-TRN-01, -04, -05; BR-TRN-01; PD-07, PD-10, PD-26)."""

import json
from pathlib import Path

import pytest

from annx.tests.conftest import auth
from app.modules.audit import service as audit

API = "/api/annx/v1"


def _sob(client, who="rep", **params):
    return {r["owner_name"]: r for r in client.get(f"{API}/transactions", params=params, headers=auth(who)).json()}


def _submit_maria(client):
    maria = _sob(client)["Maria Delgado"]
    r = client.post(f"{API}/transactions/{maria['id']}/submit", headers=auth("rep"))
    assert r.status_code == 200, r.text
    return maria["id"], r.json()["confirmation_number"]


def _run(client, who="operator"):
    return client.post(f"{API}/transmission/runs", headers=auth(who))


def _upload(client, payload, who="operator", name="rejects.json"):
    raw = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return client.post(f"{API}/transmission/inbound", files={"file": (name, raw, "application/json")},
                       headers=auth(who))


def _transmitted(client):
    tx_id, number = _submit_maria(client)
    files = _run(client).json()["files"]
    return tx_id, number, files[0]


# ---------------------------------------------------------------- outbound (LA-TRN-01, PD-10)


def test_run_writes_file_and_transmits(client, settings):
    tx_id, number = _submit_maria(client)
    r = _run(client)
    assert r.status_code == 201, r.text
    out = r.json()
    assert out["transmitted"] == 1 and len(out["files"]) == 1
    f = out["files"][0]
    assert f["filename"].startswith("DTCC-APP-SRS01-EAC01-") and f["record_count"] == 1
    path = Path(f["path"])
    assert path.is_file() and path.parent == Path(settings.outbox_dir).resolve() / "dtcc"  # local folder only
    content = json.loads(path.read_text(encoding="utf-8"))
    assert content["file_type"] == "annx.dtcc_application.v1" and content["simulated"] is True
    rec = content["records"][0]
    assert rec["confirmation_number"] == number and rec["owner"]["tax_id_last4"] == "0417"
    assert set(rec["owner"]) == {"first_name", "last_name", "dob", "tax_id_last4"}  # no other identifiers
    tx = client.get(f"{API}/transactions/{tx_id}", headers=auth("rep")).json()
    assert tx["status"] == "transmitted" and tx["transmitted_at"] and tx["actions"] == ["view"]
    events = client.get(f"{API}/transactions/{tx_id}/timeline", headers=auth("rep")).json()
    assert events[-1]["kind"] == "transmitted" and events[-1]["detail"]["file"] == f["filename"]
    detail = client.get(f"{API}/transmission/outbound/{f['id']}", headers=auth("operator")).json()
    assert json.loads(detail["content"]) == content
    again = _run(client).json()
    assert again["files"] == [] and again["transmitted"] == 0


def test_only_submitted_cases_are_sent(client):
    """BR-TRN-01: a case waiting at review is sent only after approval."""
    evelyn = _sob(client)["Evelyn Park"]
    assert _run(client).json()["transmitted"] == 0
    client.post(f"{API}/transactions/{evelyn['id']}/decisions", json={"outcome": "approve", "comment": ""},
                headers=auth("reviewer"))
    assert _run(client).json()["transmitted"] == 1
    assert _sob(client)["Evelyn Park"]["status"] == "transmitted"


def test_transmission_permissions_and_visibility(client):
    _transmitted(client)
    for who in ("rep", "firm_admin", "carrier_analyst", "ops"):
        assert _run(client, who).status_code == 403
    assert len(client.get(f"{API}/transmission/outbound", headers=auth("operator")).json()) == 1
    assert len(client.get(f"{API}/transmission/outbound", headers=auth("ops")).json()) == 1  # own firm
    assert client.get(f"{API}/transmission/outbound", headers=auth("harbor_admin")).json() == []
    assert client.get(f"{API}/transmission/outbound", headers=auth("carrier_analyst")).status_code == 403


# ---------------------------------------------------------------- rejects (LA-TRN-04, PD-07)


def test_reject_flags_case_and_notifies_rep(client):
    tx_id, number, f = _transmitted(client)
    sample = client.get(f"{API}/transmission/outbound/{f['id']}/sample-reject", headers=auth("operator")).json()
    assert sample["records"][0]["confirmation_number"] == number
    r = _upload(client, sample)
    assert r.status_code == 201
    assert r.json()["status"] == "processed" and r.json()["matched"] == 1 and r.json()["problems"] == []
    tx = client.get(f"{API}/transactions/{tx_id}", headers=auth("rep")).json()
    assert tx["status"] == "transmitted" and tx["rejected_at"] and tx["reject_code"] == "NIGO-14"  # PD-07
    events = client.get(f"{API}/transactions/{tx_id}/timeline", headers=auth("rep")).json()
    assert events[-1]["kind"] == "rejected_by_carrier"
    mail = client.get(f"{API}/notifications", headers=auth("rep")).json()[0]
    assert mail["kind"] == "carrier_reject" and mail["channel"] == "email" and number in mail["subject"]
    dash = client.get(f"{API}/dashboard", headers=auth("rep")).json()
    assert [x["confirmation_number"] for x in dash["recent_rejects"]] == [number]
    assert list(_sob(client, rejected=True)) == ["Maria Delgado"]
    assert "Maria Delgado" not in _sob(client, rejected=False)
    assert client.get(f"{API}/dashboard", headers=auth("operator")).json()["recent_rejects"][0]["reject_code"] == \
        "NIGO-14"
    assert client.get(f"{API}/dashboard", headers=auth("harbor_admin")).json()["recent_rejects"] == []


def test_reject_records_that_cannot_be_applied(client):
    _, number, f = _transmitted(client)
    evelyn = _sob(client)["Evelyn Park"]  # under review, not transmitted
    rec = {"distributor_code": "SRS01", "reason_code": "X1", "reason": "test"}
    payload = {"file_type": "annx.dtcc_reject.v1", "carrier_code": "EAC01", "records": [
        {**rec, "confirmation_number": "AX-1999-000001"},
        {**rec, "confirmation_number": evelyn["confirmation_number"]},
        {**rec, "distributor_code": "NOPE", "confirmation_number": number},
        {**rec, "confirmation_number": number},
        {**rec, "confirmation_number": number},
    ]}
    out = _upload(client, payload).json()
    assert out["matched"] == 1
    assert [p["record"] for p in out["problems"]] == [0, 1, 2, 4]
    assert "already rejected" in out["problems"][-1]["message"]
    wrong_carrier = {**payload, "carrier_code": "XYZ01", "records": [{**rec, "confirmation_number": number}]}
    assert "was not sent to XYZ01" in _upload(client, wrong_carrier).json()["problems"][0]["message"]


@pytest.mark.parametrize(("payload", "message"), [
    (b"{not json", "Expecting property name"),
    ({"file_type": "something.else", "carrier_code": "EAC01",
      "records": [{"distributor_code": "SRS01", "confirmation_number": "A", "reason_code": "X", "reason": "y"}]},
     "file_type must be"),
    ({"file_type": "annx.dtcc_reject.v1", "carrier_code": "EAC01", "records": []}, "records"),
])
def test_unusable_reject_file_fails(client, payload, message):
    out = _upload(client, payload).json()
    assert out["status"] == "failed" and out["matched"] == 0 and message in out["problems"][0]["message"]
    files = client.get(f"{API}/transmission/inbound", headers=auth("operator")).json()
    assert files[0]["id"] == out["id"]  # kept, with its result


def test_reject_upload_permissions(client):
    assert _upload(client, {"x": 1}, who="ops").status_code == 403
    assert _upload(client, {"x": 1}, who="carrier_analyst").status_code == 403
    assert client.get(f"{API}/transmission/inbound", headers=auth("rep")).status_code == 403


def test_audit_chains(client, db, seed):
    _, _, f = _transmitted(client)
    sample = client.get(f"{API}/transmission/outbound/{f['id']}/sample-reject", headers=auth("operator")).json()
    _upload(client, sample)
    assert audit.verify_chain(db, seed.tenants["annx-summit"].id).ok
    assert audit.verify_chain(db, seed.tenants["annx-platform"].id).ok
