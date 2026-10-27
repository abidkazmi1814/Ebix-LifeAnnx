"""Notification outbox (SPEC §2 flow 6, FR-19, US-08; LA-NTF-01…03; BR-NTF-01, -02; PD-11, PD-25).

Recipients are not defined in the specification (G-25). Prototype default PD-25:
  - review arrival (BR-NTF-01): every user who can work the review queue for the case's business unit;
  - approval, decline and close: the rep who submitted the case;
  - product, question and restriction changes: every user who can create transactions in the firm;
  - pending reviews: reviewers of a case that has waited at the stop longer than 24 hours, at most once a day.
"""

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal, load_principal
from annx.review.models import Notification
from annx.transactions.models import Transaction, TxEvent, TxStatus
from app.core.db import utcnow
from app.modules.identity.models import User
from app.modules.identity.service import principal_for

PENDING_REVIEW_AFTER = timedelta(hours=24)


def holders(db: Session, tenant_id: str, action: str, unit_id: str | None = None) -> list[User]:
    """Active users of the firm who hold the action (in the unit, when one is given)."""
    out = []
    for user in db.scalars(select(User).where(User.tenant_id == tenant_id, User.active.is_(True))
                           .order_by(User.name)):
        p = load_principal(db, principal_for(user))
        if p.can(action, unit_id) if unit_id else p.can(action):
            out.append(user)
    return out


def notify(db: Session, tenant_id: str, users: list[User], *, channel: str, kind: str, subject: str, body: str,
           transaction_id: str | None = None, exclude: str | None = None) -> int:
    count = 0
    for u in users:
        if u.id == exclude:
            continue
        db.add(Notification(tenant_id=tenant_id, recipient_id=u.id, recipient_email=u.email, channel=channel,
                            kind=kind, subject=subject[:300], body=body, transaction_id=transaction_id))
        count += 1
    db.flush()
    return count


def change_alert(db: Session, tenant_id: str, kind: str, subject: str, body: str, actor_id: str | None) -> int:
    """LA-NTF-02: product, question or restriction change."""
    return notify(db, tenant_id, holders(db, tenant_id, "transaction.create"), channel="alert", kind=kind,
                  subject=subject, body=body, exclude=actor_id)


def pending_review_alerts(db: Session, tenant_id: str, now: datetime | None = None) -> int:
    """LA-NTF-03: remind reviewers of cases waiting longer than 24 hours (once per case per day)."""
    now = now or utcnow()
    sent = 0
    for tx in db.scalars(select(Transaction).where(Transaction.tenant_id == tenant_id,
                                                   Transaction.status == TxStatus.UNDER_REVIEW)):
        if tx.submitted_at is None or now - tx.submitted_at < PENDING_REVIEW_AFTER:
            continue
        # one reminder when 24 hours have passed, then one more per further day
        due = int((now - tx.submitted_at - PENDING_REVIEW_AFTER) / timedelta(days=1)) + 1
        sent_before = db.scalar(select(func.count()).select_from(TxEvent).where(
            TxEvent.tenant_id == tenant_id, TxEvent.transaction_id == tx.id, TxEvent.kind == "review_reminder")) or 0
        if sent_before >= due:
            continue
        hours = int((now - tx.submitted_at).total_seconds() // 3600)
        position = db.scalar(select(func.count()).select_from(TxEvent).where(
            TxEvent.tenant_id == tenant_id, TxEvent.transaction_id == tx.id)) or 0
        db.add(TxEvent(tenant_id=tenant_id, transaction_id=tx.id, position=position, kind="review_reminder",
                       detail={"waiting_hours": hours}))
        sent += notify(db, tenant_id, holders(db, tenant_id, "review.queue", tx.business_unit_id), channel="alert",
                       kind="review_pending", transaction_id=tx.id,
                       subject=f"Waiting {hours} h for review: {tx.confirmation_number} {tx.owner_name}",
                       body=f"{tx.carrier_product_code} {tx.product_name}, "
                            f"submitted {tx.submitted_at:%Y-%m-%d %H:%M} UTC.")
    return sent


def mine(db: Session, p: AnnxPrincipal, unread_only: bool = False) -> list[Notification]:
    q = select(Notification).where(Notification.tenant_id == p.tenant_id, Notification.recipient_id == p.user_id)
    if unread_only:
        q = q.where(Notification.read.is_(False))
    return list(db.scalars(q.order_by(Notification.created_at.desc()).limit(200)))


def mark_read(db: Session, p: AnnxPrincipal, notification_id: str | None = None) -> int:
    count = 0
    for n in mine(db, p, unread_only=True):
        if notification_id is None or n.id == notification_id:
            n.read = True
            count += 1
    db.flush()
    return count
