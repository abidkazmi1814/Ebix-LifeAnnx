"""Audit log: every rule run, AI output and human decision is recorded here.

Events are written in the caller's transaction, so an action and its audit record commit
or roll back together. Each tenant has its own chain; `verify_chain` recomputes it.
"""

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.modules.audit.models import AuditEvent
from app.modules.identity.permissions import Principal

GENESIS_HASH = "0" * 64


def _normalize(payload: dict[str, Any] | None) -> dict[str, Any]:
    # Round-trip through JSON so what we hash is exactly what the JSON column stores.
    return json.loads(json.dumps(payload or {}, default=str))


def _ts(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def compute_hash(prev_hash: str, e: AuditEvent) -> str:
    body = {
        "tenant_id": e.tenant_id,
        "seq": e.seq,
        "actor_kind": e.actor_kind,
        "actor_id": e.actor_id,
        "action": e.action,
        "entity_type": e.entity_type,
        "entity_id": e.entity_id,
        "payload": e.payload,
        "created_at": _ts(e.created_at),
    }
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256((prev_hash + canonical).encode()).hexdigest()


def _lock_tenant_chain(db: Session, tenant_id: str) -> None:
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:t))"), {"t": f"audit:{tenant_id}"})


def record(
    db: Session,
    *,
    tenant_id: str,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    payload: dict[str, Any] | None = None,
    actor_id: str | None = None,
    actor_kind: str = "user",
) -> AuditEvent:
    _lock_tenant_chain(db, tenant_id)
    last = db.execute(
        select(AuditEvent.seq, AuditEvent.hash)
        .where(AuditEvent.tenant_id == tenant_id)
        .order_by(AuditEvent.seq.desc())
        .limit(1)
    ).first()
    seq, prev_hash = (last[0] + 1, last[1]) if last else (1, GENESIS_HASH)
    event = AuditEvent(
        tenant_id=tenant_id,
        seq=seq,
        actor_kind=actor_kind,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        payload=_normalize(payload),
        prev_hash=prev_hash,
        created_at=utcnow(),
    )
    event.hash = compute_hash(prev_hash, event)
    db.add(event)
    db.flush()
    return event


def record_by(
    db: Session, principal: Principal, action: str, entity_type: str, entity_id: str | None, payload: dict | None = None
) -> AuditEvent:
    return record(
        db,
        tenant_id=principal.tenant_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        payload=payload,
        actor_id=principal.user_id,
    )


def list_events(
    db: Session,
    tenant_id: str,
    *,
    entity_id: str | None = None,
    action: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[AuditEvent]:
    q = select(AuditEvent).where(AuditEvent.tenant_id == tenant_id)
    if entity_id:
        q = q.where(AuditEvent.entity_id == entity_id)
    if action:
        q = q.where(AuditEvent.action == action)
    return list(db.scalars(q.order_by(AuditEvent.seq.desc()).limit(limit).offset(offset)))


@dataclass
class ChainVerification:
    ok: bool
    events_checked: int
    first_bad_seq: int | None = None
    reason: str | None = None


def verify_chain(db: Session, tenant_id: str) -> ChainVerification:
    prev_hash, expected_seq, checked = GENESIS_HASH, 1, 0
    rows = db.scalars(
        select(AuditEvent).where(AuditEvent.tenant_id == tenant_id).order_by(AuditEvent.seq).execution_options(
            yield_per=500
        )
    )
    for e in rows:
        if e.seq != expected_seq:
            return ChainVerification(False, checked, expected_seq, f"missing event: expected seq {expected_seq}")
        if e.prev_hash != prev_hash:
            return ChainVerification(False, checked, e.seq, "prev_hash does not match previous event")
        if compute_hash(prev_hash, e) != e.hash:
            return ChainVerification(False, checked, e.seq, "event content does not match its hash")
        prev_hash, expected_seq, checked = e.hash, expected_seq + 1, checked + 1
    return ChainVerification(True, checked)


def count_events(db: Session, tenant_id: str) -> int:
    return db.scalar(select(func.count()).select_from(AuditEvent).where(AuditEvent.tenant_id == tenant_id)) or 0


EXPORT_COLUMNS = [
    "seq", "created_at", "actor_kind", "actor_id", "action", "entity_type", "entity_id", "payload", "prev_hash",
    "hash",
]


def export_csv(db: Session, tenant_id: str) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(EXPORT_COLUMNS)
    for e in db.scalars(select(AuditEvent).where(AuditEvent.tenant_id == tenant_id).order_by(AuditEvent.seq)):
        writer.writerow(
            [
                e.seq, _ts(e.created_at), e.actor_kind, e.actor_id or "", e.action, e.entity_type,
                e.entity_id or "", json.dumps(e.payload, sort_keys=True), e.prev_hash, e.hash,
            ]
        )
    return buf.getvalue()
