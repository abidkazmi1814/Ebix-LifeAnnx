"""Increment 7: submission, review queue and decisions, notifications, dashboard (LA-SUB-01…04, LA-REV-01…07,
LA-NTF-01…03; US-07, US-08, US-10; BR-SUB-01…05, BR-REV-01…06, BR-NTF-01, -02; PD-01, PD-05, PD-06, PD-11, PD-24,
PD-25)."""

import re
from datetime import timedelta

from annx.review import notifications
from annx.tests.conftest import auth
from annx.tests.test_validation import LOW, _complete, _save, _validate
from app.core.db import utcnow
from app.modules.audit import service as audit

API = "/api/annx/v1"
YEAR = utcnow().year
AUTOFAIL = {**LOW, "IS_REPLACEMENT": "yes", "SURRENDER_CHARGE": "yes"}


def _sob(client, who="rep"):
    return {r["owner_name"]: r for r in client.get(f"{API}/transactions", headers=auth(who)).json()}


def _submit(client, tx_id, who="rep", **headers):
    return client.post(f"{API}/transactions/{tx_id}/submit", headers={**auth(who), **headers})


def _decide(client, tx_id, outcome, comment="", who="reviewer"):
    return client.post(f"{API}/transactions/{tx_id}/decisions", json={"outcome": outcome, "comment": comment},
                       headers=auth(who))


def _notes(client, who):
    return client.get(f"{API}/notifications", headers=auth(who)).json()


def _review_case(client):
    """A validated case that needs review (AutoFail), submitted."""
    tx_id = _complete(client, questions={"answers": AUTOFAIL},
                      payments={"premium": 50000, "method": "check", "is_replacement": True,
                                "exchanges": [{"company": "Old Life", "policy_number": "P-1"}]},
                      authorizations={"disclosure_acknowledged": True, "replacement_notice_signed": True,
                                      "signed_date": utcnow().date().isoformat()})
    assert _validate(client, tx_id)["latest"]["review_required"]
    r = _submit(client, tx_id)
    assert r.status_code == 200, r.text
    return tx_id, r.json()


# ---------------------------------------------------------------- seeded queue (LA-REV-01, AC-REV-02)


def test_seeded_queue_and_arrival_email(client):
    q = client.get(f"{API}/review-queue", headers=auth("reviewer"))
    assert q.status_code == 200
    item = next(i for i in q.json() if i["owner_name"] == "Evelyn Park")
    assert item["status"] == "under_review" and item["confirmation_number"] == f"AX-{YEAR}-000001"
    assert "Replacement scored" in " ".join(item["review_reasons"]) and item["warnings"] >= 1
    assert "decide" in item["actions"] and "edit" not in item["actions"]  # BR-REV-01 read-only
    arrival = [n for n in _notes(client, "reviewer") if n["kind"] == "review_arrival"]
    assert arrival and arrival[0]["channel"] == "email" and "Evelyn Park" in arrival[0]["subject"]
    assert arrival[0]["recipient_email"] == "morgan.chen@srs.example"
    assert client.get(f"{API}/review-queue", headers=auth("rep")).status_code == 403
    assert client.get(f"{API}/review-queue", headers=auth("firm_admin")).status_code == 403


# ---------------------------------------------------------------- submission (US-07)


def test_submit_without_review(client):
    """AC-SUB-01: confirmation number, lock, next step."""
    maria = _sob(client)["Maria Delgado"]
    r = _submit(client, maria["id"])
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["status"] == "submitted" and out["next_step"] == "transmission" and out["review_stop"] is None
    assert re.fullmatch(rf"AX-{YEAR}-\d{{6}}", out["confirmation_number"])  # PD-06
    assert out["confirmation_number"] == f"AX-{YEAR}-000002"
    assert _sob(client)["Maria Delgado"]["actions"] == ["view"]
    assert client.patch(f"{API}/transactions/{maria['id']}", json={"section": "plan", "value": {}},
                        headers=auth("rep")).status_code == 409  # BR-SUB-03
    events = client.get(f"{API}/transactions/{maria['id']}/timeline", headers=auth("rep")).json()
    assert events[-1]["kind"] == "submitted"
    assert events[-1]["detail"]["confirmation_number"] == out["confirmation_number"]


def test_idempotent_submit(client):
    """BR-SUB-05."""
    maria = _sob(client)["Maria Delgado"]["id"]
    first = _submit(client, maria, **{"Idempotency-Key": "submit-1"})
    again = _submit(client, maria, **{"Idempotency-Key": "submit-1"})
    assert again.status_code == 200 and again.json()["confirmation_number"] == first.json()["confirmation_number"]
    assert _submit(client, maria).status_code == 409


def test_submit_refusals(client):
    """BR-SUB-01 / AC-SUB-02 / PD-05."""
    r = _submit(client, _sob(client)["Henry Osei"]["id"])
    assert r.status_code == 409 and "validation found" in r.json()["error"]["message"]
    tx_id = _complete(client)
    assert "validate the application first" in _submit(client, tx_id).json()["error"]["message"]
    _validate(client, tx_id)
    _save(client, tx_id, "payout", {"payout_option": "none_deferred", "annuity_date": "2041-01-01"})
    assert "changed since it was validated" in _submit(client, tx_id).json()["error"]["message"]
    _validate(client, tx_id)
    assert _submit(client, tx_id, "ops").status_code == 403
    assert _submit(client, tx_id, "rep2").status_code == 404


def test_numbers_are_unique(client):
    """AC-SUB-03."""
    numbers = {_submit(client, _validate_ok(client)).json()["confirmation_number"] for _ in range(3)}
    assert len(numbers) == 3


def _validate_ok(client):
    tx_id = _complete(client)
    assert _validate(client, tx_id)["can_submit"]
    return tx_id


def test_submit_with_review(client):
    """AC-VAL-05b / AC-REV-02: routed to the stop; the reviewer gets the arrival email."""
    tx_id, out = _review_case(client)
    assert out["status"] == "under_review" and out["next_step"] == "suitability_review"
    assert out["review_stop"] == "Principal suitability review"
    assert tx_id in {i["id"] for i in client.get(f"{API}/review-queue", headers=auth("reviewer")).json()}
    assert any(n["transaction_id"] == tx_id and n["kind"] == "review_arrival" for n in _notes(client, "reviewer"))
    assert not any(n["kind"] == "review_arrival" for n in _notes(client, "rep"))


# ---------------------------------------------------------------- decisions (US-10)


def test_approve(client):
    tx_id, out = _review_case(client)
    r = _decide(client, tx_id, "approve", "Documentation complete.")
    assert r.status_code == 201 and r.json()["reviewer_name"] == "Morgan Chen"
    tx = client.get(f"{API}/transactions/{tx_id}", headers=auth("rep")).json()
    assert tx["status"] == "submitted" and tx["confirmation_number"] == out["confirmation_number"]  # BR-REV-05
    decisions = client.get(f"{API}/transactions/{tx_id}/decisions", headers=auth("rep")).json()
    assert [(d["outcome"], d["reviewer_name"]) for d in decisions] == [("approve", "Morgan Chen")]  # BR-REV-06
    mail = next(n for n in _notes(client, "rep") if n["transaction_id"] == tx_id)
    assert mail["kind"] == "review_approved" and mail["channel"] == "email"
    assert tx_id not in {i["id"] for i in client.get(f"{API}/review-queue", headers=auth("reviewer")).json()}


def test_decline_returns_to_rep_and_resubmit(client):
    """BR-REV-04 / AC-REV-05: back to Pending, editable, with the comment; validate again before resubmitting."""
    tx_id, out = _review_case(client)
    assert _decide(client, tx_id, "decline", "Add the surrender-charge disclosure.").status_code == 201
    row = next(r for r in client.get(f"{API}/transactions", headers=auth("rep")).json() if r["id"] == tx_id)
    assert row["status"] == "pending" and row["returned"] and "edit" in row["actions"]
    mail = next(n for n in _notes(client, "rep") if n["transaction_id"] == tx_id)
    assert mail["kind"] == "review_declined" and "surrender-charge disclosure" in mail["body"]
    r = _submit(client, tx_id)
    assert r.status_code == 409 and "came back from review" in r.json()["error"]["message"]
    _validate(client, tx_id)
    again = _submit(client, tx_id).json()
    assert again["status"] == "under_review" and again["confirmation_number"] == out["confirmation_number"]
    dash = client.get(f"{API}/dashboard", headers=auth("rep")).json()
    assert dash["returned_to_me"] == []


def test_close(client):
    tx_id, _ = _review_case(client)
    assert _decide(client, tx_id, "close", "Client withdrew.").status_code == 201
    tx = client.get(f"{API}/transactions/{tx_id}", headers=auth("rep")).json()
    assert tx["status"] == "closed" and tx["actions"] == ["view"]
    assert any(n["kind"] == "review_closed" for n in _notes(client, "rep"))


def test_decision_checks(client):
    tx_id, _ = _review_case(client)
    assert _decide(client, tx_id, "decline").status_code == 422  # needs a comment
    assert _decide(client, tx_id, "maybe", "x").status_code == 422
    assert _decide(client, tx_id, "approve", "x" * 8001).status_code == 422  # AC-REV-04
    assert _decide(client, tx_id, "approve", who="rep").status_code == 403
    assert _decide(client, tx_id, "approve", who="harbor_admin").status_code == 403
    assert _decide(client, tx_id, "approve", "ok").status_code == 201
    assert _decide(client, tx_id, "approve", "again").status_code == 409


def test_cannot_review_own_case(client, seed):
    """PD-24: a rep who also holds the reviewer role cannot decide their own case."""
    users = {u["email"]: u for u in client.get(f"{API}/users", headers=auth("firm_admin")).json()}
    roles = {r["name"]: r for r in client.get(f"{API}/roles", headers=auth("firm_admin")).json()}
    client.post(f"{API}/users/{users['alex.rivera@srs.example']['id']}/roles",
                json={"role_id": roles["Reviewer"]["id"], "business_unit_id": None}, headers=auth("firm_admin"))
    evelyn = _sob(client)["Evelyn Park"]
    assert "decide" not in evelyn["actions"]
    r = _decide(client, evelyn["id"], "approve", who="rep")
    assert r.status_code == 403 and "PD-24" in r.json()["error"]["message"]


# ---------------------------------------------------------------- notifications (LA-NTF)


def test_change_alerts_and_read(client):
    """LA-NTF-02: a restriction change alerts the firm's reps, not the person who made it."""
    before = len(_notes(client, "rep"))
    client.post(f"{API}/restrictions", headers=auth("compliance"), json={
        "name": "No e-signature", "level": "cross_product", "restriction_type": "e_signature",
        "values": {"allowed": False}, "effective_date": utcnow().date().isoformat()})
    notes = _notes(client, "rep")
    assert len(notes) == before + 1 and notes[0]["kind"] == "restriction_change" and notes[0]["channel"] == "alert"
    assert not any(n["subject"].endswith("No e-signature") for n in _notes(client, "compliance"))
    assert client.post(f"{API}/notifications/{notes[0]['id']}/read", headers=auth("rep")).json() == {"marked": 1}
    unread = client.get(f"{API}/notifications", params={"unread": True}, headers=auth("rep")).json()
    assert notes[0]["id"] not in {n["id"] for n in unread}
    assert client.post(f"{API}/notifications/read-all", headers=auth("rep")).json()["marked"] == len(unread)
    assert client.get(f"{API}/dashboard", headers=auth("rep")).json()["unread_notifications"] == 0


def test_pending_review_alerts(db, seed):
    """LA-NTF-03 / PD-25: after 24 hours waiting, once a day."""
    tid = seed.tenants["annx-summit"].id
    now = utcnow()
    assert notifications.pending_review_alerts(db, tid, now) == 0
    later = now + timedelta(hours=25)
    assert notifications.pending_review_alerts(db, tid, later) == 1  # Morgan Chen, for Evelyn Park
    assert notifications.pending_review_alerts(db, tid, later + timedelta(hours=2)) == 0
    assert notifications.pending_review_alerts(db, tid, later + timedelta(days=1, hours=1)) == 1


# ---------------------------------------------------------------- dashboard


def test_dashboard_by_role(client):
    rep = client.get(f"{API}/dashboard", headers=auth("rep")).json()
    assert rep["status_counts"] == {"pending": 2, "under_review": 1} and rep["my_pending"] == 2
    assert "review_queue" not in rep and rep["recent_rejects"] == []
    reviewer = client.get(f"{API}/dashboard", headers=auth("reviewer")).json()
    assert reviewer["review_queue"]["count"] == 1
    admin = client.get(f"{API}/dashboard", headers=auth("product_admin")).json()
    assert admin["products_awaiting_activation"] == []  # all three available products are on
    carrier = client.get(f"{API}/dashboard", headers=auth("carrier_analyst")).json()
    assert carrier["carrier_scheduled_products"] == ["EAC-FIA-7B (test)"] and "status_counts" not in carrier


def test_audit_chain(client, db, seed):
    tx_id, _ = _review_case(client)
    _decide(client, tx_id, "decline", "Fix it.")
    assert audit.verify_chain(db, seed.tenants["annx-summit"].id).ok
