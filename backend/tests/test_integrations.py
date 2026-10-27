import copy
from pathlib import Path

from app.seed_data import SAMPLE_CASES
from tests.conftest import auth

API = "/api/v1"
SAMPLE_CSV = (Path(__file__).parents[1] / "samples" / "status_events_sample.csv").read_text()
HEADER = "event_id,partner_ref,event_type,occurred_at,status,requirement_code,description,sla_days,detail\n"


def _payload(**overrides):
    spec = copy.deepcopy(SAMPLE_CASES[2])  # LA-1055 shape
    body = {
        "product_type": "iul",
        "product_name": "Partner IUL (fictional)",
        "carrier_name": "Example Mutual Life (fictional)",
        "advisor_email": "alex.rivera@summit.example",
        "app_data": spec["app_data"],
    }
    body.update(overrides)
    return body


def _import(client, text, who="summit_admin"):
    r = client.post(f"{API}/integrations/status-events/import", files={"file": ("events.csv", text, "text/csv")},
                    headers=auth(who))
    assert r.status_code == 200, r.text
    return r.json()


def _case(client, number):
    rows = client.get(f"{API}/cases", params={"q": number}, headers=auth("summit_cm")).json()
    case_id = next(r["id"] for r in rows if r["case_number"] == number)
    return client.get(f"{API}/cases/{case_id}", headers=auth("summit_cm")).json()


# ---------------------------------------------------------------- upsert


def test_upsert_is_idempotent(client):
    url = f"{API}/integrations/cases/PARTNER-500"
    r = client.put(url, json=_payload(), headers=auth("summit_admin"))
    assert r.status_code == 201 and r.json()["created"] is True
    first = r.json()
    for _ in range(3):
        r = client.put(url, json=_payload(), headers=auth("summit_admin"))
        assert r.status_code == 200
        assert r.json()["created"] is False and r.json()["changed_sections"] == []
        assert r.json()["case_id"] == first["case_id"] and r.json()["data_version"] == first["data_version"]
    cases = client.get(f"{API}/cases", params={"q": "PARTNER-500"}, headers=auth("summit_cm")).json()
    assert len(cases) == 1
    timeline = client.get(f"{API}/cases/{first['case_id']}/timeline", headers=auth("summit_cm")).json()
    assert timeline[-1]["source"] == "import"


def test_upsert_applies_changes_and_guards(client):
    url = f"{API}/integrations/cases/PARTNER-501"
    created = client.put(url, json=_payload(), headers=auth("summit_admin")).json()
    changed = _payload()
    changed["app_data"]["forms"] = {**changed["app_data"]["forms"], "illustration_version": "2026.2"}
    r = client.put(url, json=changed, headers=auth("summit_admin"))
    assert r.json()["changed_sections"] == ["app_data.forms"]
    assert r.json()["data_version"] == created["data_version"] + 1
    run = client.post(f"{API}/cases/{created['case_id']}/readiness-checks", headers=auth("summit_cm")).json()
    assert run["findings"] == []

    assert client.put(url, json=_payload(product_type="fia"), headers=auth("summit_admin")).status_code == 409
    other = _payload(advisor_email="jordan.lee@summit.example")
    assert client.put(url, json=other, headers=auth("summit_admin")).status_code == 409
    bad = _payload(advisor_email="priya.shah@summit.example")  # a case manager, not an advisor
    assert client.put(f"{API}/integrations/cases/PARTNER-502", json=bad,
                      headers=auth("summit_admin")).status_code == 422


def test_upsert_on_submitted_case(client):
    url = f"{API}/integrations/cases/PARTNER-503"
    created = client.put(url, json=_payload(), headers=auth("summit_admin")).json()
    client.post(f"{API}/cases/{created['case_id']}/submit", headers=auth("summit_advisor"))
    assert client.put(url, json=_payload(), headers=auth("summit_admin")).status_code == 200  # replay is fine
    changed = _payload(product_name="Renamed")
    assert client.put(url, json=changed, headers=auth("summit_admin")).status_code == 409


def test_upsert_permissions_and_tenant_isolation(client):
    url = f"{API}/integrations/cases/EAPP-77310"  # LA-1042's partner_ref in summit
    assert client.put(url, json=_payload(), headers=auth("summit_cm")).status_code == 403
    harbor = _payload(advisor_email="casey.nguyen@harbor.example")
    r = client.put(url, json=harbor, headers=auth("harbor_admin"))
    assert r.status_code == 201  # same partner ref in another tenant is a different case
    assert _case(client, "LA-1042")["product_type"] == "term_life"


# ---------------------------------------------------------------- CSV import


def test_sample_import_applies_dedupes_and_dead_letters(client):
    result = _import(client, SAMPLE_CSV)
    assert result["rows_total"] == 8
    assert (result["applied"], result["duplicates"], result["dead_lettered"]) == (5, 1, 2)
    errors = {d["row_number"]: d["error"] for d in result["dead_letters"]}
    assert "no case with partner_ref 'EAPP-99999'" in errors[8]
    assert "unknown carrier status 'Teleported'" in errors[9]

    la1042 = _case(client, "LA-1042")
    reqs = {r["code"]: r for r in client.get(f"{API}/cases/{la1042['id']}/requirements",
                                             headers=auth("summit_cm")).json()}
    assert reqs["MIB-CHECK"]["status"] == "open" and reqs["MIB-CHECK"]["sla_days"] == 7
    assert reqs["APS"]["status"] == "received"
    la1055 = _case(client, "LA-1055")
    assert la1055["status"] == "in_underwriting" and la1055["carrier_status"] == "Pending"
    timeline = client.get(f"{API}/cases/{la1055['id']}/timeline", headers=auth("summit_cm")).json()
    imported = [e for e in timeline if e["source"] == "import"]
    assert {e["detail"].get("to") for e in imported} == {"nigo", "in_underwriting"}
    assert imported[0]["occurred_at"].startswith("2026-10-23")  # timeline uses the carrier's event time
    an = _case(client, "AN-2088")
    events = client.get(f"{API}/cases/{an['id']}/timeline", headers=auth("summit_cm")).json()
    assert any(e["type"] == "transfer" for e in events)


def test_reimport_is_idempotent(client):
    _import(client, SAMPLE_CSV)
    before = _case(client, "LA-1042")
    again = _import(client, SAMPLE_CSV)
    assert (again["applied"], again["duplicates"]) == (0, 6)
    assert again["dead_lettered"] == 2  # still unfixable, kept for follow-up
    after = _case(client, "LA-1042")
    assert after["open_requirements"] == before["open_requirements"]


def test_hash_dedupe_without_event_ids(client):
    row = "EAPP-77422,requirement_opened,2026-10-25T10:00:00Z,,SURR-FORM,Surrender form,5,\n"
    text = "partner_ref,event_type,occurred_at,status,requirement_code,description,sla_days,detail\n" + row + row
    result = _import(client, text)
    assert (result["applied"], result["duplicates"]) == (1, 1)


def test_dead_letter_reasons(client):
    text = HEADER + "\n".join([
        "A1,EAPP-77310,explode,2026-10-25T10:00:00Z,,,,,",
        "A2,EAPP-77310,requirement_received,2026-10-25T10:00:00Z,,NOPE,,,",
        "A3,EAPP-77310,status,not-a-date,Submitted,,,,",
        "A4,,status,2026-10-25T10:00:00Z,Submitted,,,,",
        "A5,EAPP-77310,requirement_opened,2026-10-25T10:00:00Z,,X-1,desc,abc,",
        "A6,EAPP-77310,issued,2026-10-25T10:00:00Z,,,,,",
        "A7,EAPP-77310,status,2026-10-26T10:00:00Z,Submitted,,,,",
    ]) + "\n"
    result = _import(client, text)
    assert result["applied"] == 1 and result["dead_lettered"] == 6
    errors = [d["error"] for d in result["dead_letters"]]
    for fragment in ("unknown event_type", "no open requirement 'NOPE'", "not an ISO-8601", "partner_ref is required",
                     "sla_days 'abc'", "already issued"):
        assert any(fragment in e for e in errors), fragment
    assert _case(client, "LA-1042")["status"] == "issued"
    listed = client.get(f"{API}/integrations/dead-letters", headers=auth("summit_admin")).json()
    assert len(listed) == 6 and listed[0]["raw"]["partner_ref"] is not None


def test_import_validation_and_permissions(client):
    assert client.post(f"{API}/integrations/status-events/import", files={"file": ("x.csv", SAMPLE_CSV)},
                       headers=auth("summit_cm")).status_code == 403
    r = client.post(f"{API}/integrations/status-events/import", files={"file": ("x.csv", "a,b\n1,2\n")},
                    headers=auth("summit_admin"))
    assert r.status_code == 422
    r = client.post(f"{API}/integrations/status-events/import", content=SAMPLE_CSV.encode(),
                    headers={**auth("summit_admin"), "Content-Type": "text/csv"})
    assert r.status_code == 200 and r.json()["applied"] == 5
    batches = client.get(f"{API}/integrations/imports", headers=auth("summit_admin")).json()
    assert len(batches) == 1
    assert client.get(f"{API}/integrations/imports", headers=auth("harbor_admin")).json() == []


def test_import_keeps_tenants_apart(client):
    result = _import(client, SAMPLE_CSV, who="harbor_admin")
    # Summit's partner refs are unknown in harbor, so every row (even the repeated one) is dead-lettered.
    assert result["applied"] == 0 and result["dead_lettered"] == 8


def test_audit_chain_valid_after_import_with_rolled_back_rows(client):
    _import(client, SAMPLE_CSV)
    _import(client, HEADER + "B1,EAPP-77310,requirement_received,2026-10-25T10:00:00Z,,NOPE,,,\n")
    r = client.get(f"{API}/audit/verify", headers=auth("summit_admin")).json()
    assert r["ok"] is True, r
