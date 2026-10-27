"""Audit view, verification and export (SPEC FR-21, US-20, §8, §9, §10; LA-AUD-01…04; AC-AUD-02, -03).

Reuses the LifeAnnx hash-chained audit log read-only: one chain per firm, append-only (there is no endpoint to change
or delete an event). Adds what Annx needs: filters by period, action and person, user names, and a CSV export for a
period that carries the chain check with it.
"""

import csv
import io
import json
from datetime import UTC, date, datetime, time

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal, require_action
from annx.shelf.service import user_names
from app.core.deps import get_db
from app.core.errors import ValidationFailed
from app.modules.audit import service as audit
from app.modules.audit.models import AuditEvent

router = APIRouter(tags=["audit"])
auditor = require_action("audit.view")
MAX_ROWS = 500


class EventOut(BaseModel):
    seq: int
    created_at: datetime
    actor_kind: str
    actor_id: str | None
    actor_name: str
    action: str
    entity_type: str
    entity_id: str | None
    payload: dict
    prev_hash: str
    hash: str


class PageOut(BaseModel):
    total: int
    events: list[EventOut]


class VerifyOut(BaseModel):
    ok: bool
    events_checked: int
    first_bad_seq: int | None
    reason: str | None


def _query(tenant_id: str, date_from: date | None, date_to: date | None, action: str | None, actor: str | None,
           entity_id: str | None):  # noqa: ANN202
    if date_from and date_to and date_from > date_to:
        raise ValidationFailed("the period starts after it ends")
    q = select(AuditEvent).where(AuditEvent.tenant_id == tenant_id)
    if date_from:
        q = q.where(AuditEvent.created_at >= datetime.combine(date_from, time.min, tzinfo=UTC))
    if date_to:
        q = q.where(AuditEvent.created_at <= datetime.combine(date_to, time.max, tzinfo=UTC))
    if action:
        q = q.where(AuditEvent.action.like(f"{action}%"))  # a prefix such as "annx.review" selects a family
    if actor:
        q = q.where(AuditEvent.actor_id == actor)
    if entity_id:
        q = q.where(AuditEvent.entity_id == entity_id)
    return q


def _events(db: Session, p: AnnxPrincipal, rows: list[AuditEvent]) -> list[EventOut]:
    names = user_names(db, p.tenant_id, {e.actor_id for e in rows})
    return [EventOut(seq=e.seq, created_at=e.created_at, actor_kind=e.actor_kind, actor_id=e.actor_id,
                     actor_name=names.get(e.actor_id or "", "System" if e.actor_kind == "system" else ""),
                     action=e.action, entity_type=e.entity_type, entity_id=e.entity_id, payload=e.payload,
                     prev_hash=e.prev_hash, hash=e.hash) for e in rows]


@router.get("/audit", response_model=PageOut)
def list_events(date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
                action: str | None = Query(None, max_length=64), actor: str | None = Query(None),
                entity_id: str | None = Query(None), limit: int = Query(100, ge=1, le=MAX_ROWS),
                offset: int = Query(0, ge=0), p: AnnxPrincipal = Depends(auditor),
                db: Session = Depends(get_db)) -> PageOut:
    q = _query(p.tenant_id, date_from, date_to, action, actor, entity_id)
    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = list(db.scalars(q.order_by(AuditEvent.seq.desc()).limit(limit).offset(offset)))
    return PageOut(total=total, events=_events(db, p, rows))


@router.get("/audit/verify", response_model=VerifyOut)
def verify(p: AnnxPrincipal = Depends(auditor), db: Session = Depends(get_db)) -> VerifyOut:
    """LA-AUD-03 / AC-AUD-03: recompute the whole chain; a change or a gap is found and located."""
    r = audit.verify_chain(db, p.tenant_id)
    return VerifyOut(ok=r.ok, events_checked=r.events_checked, first_bad_seq=r.first_bad_seq, reason=r.reason)


@router.get("/audit/export")
def export(date_from: date | None = Query(None, alias="from"), date_to: date | None = Query(None, alias="to"),
           action: str | None = Query(None, max_length=64), p: AnnxPrincipal = Depends(auditor),
           db: Session = Depends(get_db)) -> Response:
    """AC-AUD-02: the events of a period as CSV, with user and time, each with its hash and the previous hash so the
    extract can be re-checked; the result of verifying the whole chain is in the first line."""
    rows = list(db.scalars(_query(p.tenant_id, date_from, date_to, action, None, None).order_by(AuditEvent.seq)))
    check = audit.verify_chain(db, p.tenant_id)
    buf = io.StringIO()
    buf.write(f"# chain verified: {'yes' if check.ok else 'NO'}; events checked: {check.events_checked}"
              + (f"; first bad event: {check.first_bad_seq} ({check.reason})" if not check.ok else "") + "\n")
    w = csv.writer(buf)
    w.writerow(["seq", "created_at", "actor", "actor_kind", "action", "entity_type", "entity_id", "payload",
                "prev_hash", "hash"])
    for e in _events(db, p, rows):
        w.writerow([e.seq, e.created_at.isoformat(), e.actor_name, e.actor_kind, e.action, e.entity_type,
                    e.entity_id or "", json.dumps(e.payload, sort_keys=True), e.prev_hash, e.hash])
    period = f"{date_from or 'start'}_{date_to or 'now'}"
    audit.record(db, tenant_id=p.tenant_id, action="annx.audit.exported", entity_type="audit",
                 payload={"from": str(date_from or ""), "to": str(date_to or ""), "events": len(rows),
                          "chain_ok": check.ok}, actor_id=p.user_id, actor_kind="user")
    db.commit()
    return Response(buf.getvalue(), media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="audit-{p.partner_code}-{period}.csv"',
        "X-Audit-Chain-Ok": "true" if check.ok else "false"})
