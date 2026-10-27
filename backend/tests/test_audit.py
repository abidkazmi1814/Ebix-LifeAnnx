import csv
import io

from sqlalchemy import text, update

from app.modules.audit import service as audit
from app.modules.audit.models import AuditEvent
from tests.conftest import auth


def _write_events(db, tenant_id, n=5):
    for i in range(n):
        audit.record(db, tenant_id=tenant_id, action="test.event", entity_type="case", entity_id=f"c{i}",
                     payload={"i": i, "nested": {"note": "x"}}, actor_kind="system")
    db.commit()


def test_chain_links_and_verifies(db, seed):
    t = seed.tenants["summit"].id
    base = audit.count_events(db, t)  # seeding already writes events
    _write_events(db, t)
    events = sorted(audit.list_events(db, t), key=lambda e: e.seq)
    assert [e.seq for e in events] == list(range(1, base + 6))
    assert events[0].prev_hash == audit.GENESIS_HASH
    assert all(b.prev_hash == a.hash for a, b in zip(events, events[1:], strict=False))
    assert audit.verify_chain(db, t).ok


def test_chains_are_per_tenant(db, seed):
    summit, harbor = seed.tenants["summit"].id, seed.tenants["harbor"].id
    base = audit.count_events(db, harbor)
    _write_events(db, summit, 3)
    _write_events(db, harbor, 2)
    seqs = sorted(e.seq for e in audit.list_events(db, harbor))
    assert seqs == list(range(1, base + 3))
    assert audit.verify_chain(db, harbor).ok


def test_tampered_payload_is_detected(db, seed):
    t = seed.tenants["summit"].id
    _write_events(db, t)
    # Core UPDATE (not the service) so the stored hash is left stale, as a tamperer would.
    db.execute(
        update(AuditEvent)
        .where(AuditEvent.tenant_id == t, AuditEvent.seq == 3)
        .values(payload={"i": 999, "nested": {"note": "x"}})
    )
    db.commit()
    db.expire_all()
    result = audit.verify_chain(db, t)
    assert not result.ok
    assert result.first_bad_seq == 3
    assert "hash" in result.reason


def test_deleted_event_is_detected(db, seed):
    t = seed.tenants["summit"].id
    _write_events(db, t)
    db.execute(text("DELETE FROM audit_events WHERE tenant_id = :t AND seq = 2"), {"t": t})
    db.commit()
    result = audit.verify_chain(db, t)
    assert not result.ok and result.first_bad_seq == 2


def test_rewritten_hash_breaks_next_link(db, seed):
    t = seed.tenants["summit"].id
    _write_events(db, t)
    db.execute(text("UPDATE audit_events SET hash = :h WHERE tenant_id = :t AND seq = 4"), {"h": "f" * 64, "t": t})
    db.commit()
    result = audit.verify_chain(db, t)
    assert not result.ok and result.first_bad_seq == 4


def test_verify_endpoint_and_csv_export(client, db, seed):
    t = seed.tenants["summit"].id
    base = audit.count_events(db, t)
    _write_events(db, t, 3)
    r = client.get("/api/v1/audit/verify", headers=auth("summit_admin"))
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["events_checked"] == base + 3

    r = client.get("/api/v1/audit/export.csv", headers=auth("summit_reviewer"))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert [row["seq"] for row in rows] == [str(i) for i in range(1, base + 4)]
    assert rows[1]["prev_hash"] == rows[0]["hash"]


def test_audit_is_role_restricted_and_tenant_scoped(client, db, seed):
    _write_events(db, seed.tenants["summit"].id, 2)
    assert client.get("/api/v1/audit", headers=auth("summit_advisor")).status_code == 403
    r = client.get("/api/v1/audit", headers=auth("harbor_admin"))
    assert r.status_code == 200 and r.json()
    assert all(e["action"] != "test.event" for e in r.json())  # summit's events never leak into harbor
