"""Increment 10: audit view, verification and export (LA-AUD-01…04; US-20; AC-AUD-02, -03)."""

import csv
import io
from datetime import timedelta

from sqlalchemy import delete, select, update

from annx.tests.conftest import auth
from annx.tests.test_review import _decide, _review_case
from app.core.db import utcnow
from app.modules.audit.models import AuditEvent

API = "/api/annx/v1"
TODAY = utcnow().date()


def _page(client, who="auditor", **params):
    r = client.get(f"{API}/audit", params=params, headers=auth(who))
    assert r.status_code == 200, r.text
    return r.json()


def _export(client, who="auditor", **params):
    r = client.get(f"{API}/audit/export", params=params, headers=auth(who))
    assert r.status_code == 200, r.text
    lines = r.text.splitlines()
    return r, lines[0], list(csv.DictReader(io.StringIO("\n".join(lines[1:]))))


def test_every_kind_of_action_is_recorded_with_user_and_time(client):
    """LA-AUD-01 / AC-AUD-02: configuration change, submission, AI output and review decision."""
    tx_id, _ = _review_case(client)
    client.post(f"{API}/transactions/{tx_id}/ai/suitability-review", headers=auth("reviewer"))
    _decide(client, tx_id, "approve", "Documented.")
    _, header, rows = _export(client, **{"from": TODAY.isoformat(), "to": TODAY.isoformat()})
    assert header.startswith("# chain verified: yes")
    by_action = {}
    for r in rows:
        by_action.setdefault(r["action"], r)
    for action, who in [("annx.restriction.created", "Casey Nguyen"), ("annx.question.created", "Casey Nguyen"),
                        ("annx.shelf.changed", "Taylor Brooks"), ("annx.transaction.submitted", "Alex Rivera"),
                        ("annx.ai.requested", "Morgan Chen"), ("annx.ai.generated", "System"),
                        ("annx.review.approve", "Morgan Chen")]:
        assert action in by_action, action
        assert by_action[action]["actor"] == who and by_action[action]["created_at"]
    assert all(r["hash"] and r["prev_hash"] for r in rows)


def test_list_filters_and_order(client, seed):
    page = _page(client)
    assert page["total"] > 20 and page["events"][0]["seq"] > page["events"][-1]["seq"]  # newest first
    restr = _page(client, action="annx.restriction")
    assert restr["total"] >= 6 and {e["action"] for e in restr["events"]} <= {
        "annx.restriction.created", "annx.restriction.changed", "annx.restriction.ended"}
    casey = seed.users["annx_dev_compliance"].id
    assert {e["actor_name"] for e in _page(client, actor=casey)["events"]} == {"Casey Nguyen"}
    tomorrow = (TODAY + timedelta(days=1)).isoformat()
    assert _page(client, **{"from": tomorrow})["total"] == 0
    r = client.get(f"{API}/audit", params={"from": tomorrow, "to": TODAY.isoformat()}, headers=auth("auditor"))
    assert r.status_code == 422
    assert len(_page(client, limit=5, offset=5)["events"]) == 5


def test_verify_detects_a_change_and_locates_it(client, db, seed):
    """LA-AUD-03 / AC-AUD-03: an event altered outside the application."""
    tid = seed.tenants["annx-summit"].id
    assert client.get(f"{API}/audit/verify", headers=auth("auditor")).json()["ok"] is True
    seq = db.scalar(select(AuditEvent.seq).where(AuditEvent.tenant_id == tid,
                                                 AuditEvent.action == "annx.restriction.created").limit(1))
    db.execute(update(AuditEvent).where(AuditEvent.tenant_id == tid, AuditEvent.seq == seq)
               .values(payload={"name": "tampered"}))
    db.commit()
    v = client.get(f"{API}/audit/verify", headers=auth("auditor")).json()
    assert v == {"ok": False, "events_checked": seq - 1, "first_bad_seq": seq,
                 "reason": "event content does not match its hash"}
    r, header, _ = _export(client)
    assert r.headers["x-audit-chain-ok"] == "false" and f"first bad event: {seq}" in header


def test_verify_detects_a_removed_event(client, db, seed):
    tid = seed.tenants["annx-summit"].id
    db.execute(delete(AuditEvent).where(AuditEvent.tenant_id == tid, AuditEvent.seq == 3))
    db.commit()
    v = client.get(f"{API}/audit/verify", headers=auth("auditor")).json()
    assert v["ok"] is False and v["first_bad_seq"] == 3 and v["reason"].startswith("missing event")


def test_append_only_and_permissions(client):
    """LA-AUD-04: no way to change or delete events through the API."""
    assert client.delete(f"{API}/audit", headers=auth("auditor")).status_code == 405
    assert client.put(f"{API}/audit", json={}, headers=auth("auditor")).status_code == 405
    assert client.get(f"{API}/audit", headers=auth("rep")).status_code == 403
    assert client.get(f"{API}/audit/verify", headers=auth("reviewer")).status_code == 403
    assert client.get(f"{API}/audit", headers=auth("firm_admin")).status_code == 200


def test_each_partner_sees_only_its_own_chain(client):
    summit = {e["entity_id"] for e in _page(client, limit=500)["events"]}
    harbor = _page(client, "harbor_admin", limit=500)
    assert harbor["total"] > 0 and not summit & {e["entity_id"] for e in harbor["events"] if e["entity_id"]}
    carrier = _page(client, "carrier_analyst", action="annx.profile_message")
    assert carrier["total"] >= 1
    assert client.get(f"{API}/audit/verify", headers=auth("carrier_analyst")).json()["ok"] is True


def test_export_is_itself_recorded(client):
    before = _page(client, action="annx.audit.exported")["total"]
    _export(client)
    after = _page(client, action="annx.audit.exported")
    assert after["total"] == before + 1 and after["events"][0]["actor_name"] == "Drew Patel"
