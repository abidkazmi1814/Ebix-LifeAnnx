"""Submission, review queue and decisions, dashboard (SPEC FR-06, FR-07, US-07, US-08, US-10, §3.5, §9;
LA-SUB-01…04, LA-REV-01…07; BR-SUB-01…05, BR-REV-01…06).

Status model (PD-01): Pending → Submitted → (Under review →) Submitted (approved, awaiting transmission) or Closed;
a decline returns the case to Pending. Transmission is increment 8. The signature step is not built (Q-05).
"""

import re
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal
from annx.review import notifications
from annx.review.models import Notification, Outcome, ReviewDecision
from annx.suitability import service as suitability
from annx.transactions import service as transactions
from annx.transactions.models import AttemptKind, Transaction, TxEvent, TxStatus
from annx.validation import service as validation
from app.core.db import utcnow
from app.core.errors import ConflictError, PermissionDenied, ValidationFailed
from app.modules.audit import service as audit
from app.modules.identity.models import User

MAX_COMMENT = 8000  # BR-REV-03
CONFIRMATION = re.compile(r"^AX-(\d{4})-(\d{6})$")


def _audit(db: Session, p: AnnxPrincipal, action: str, tx: Transaction, payload: dict) -> None:
    audit.record(db, tenant_id=tx.tenant_id, action=action, entity_type="transaction", entity_id=tx.id,
                 payload=payload, actor_id=p.user_id or None, actor_kind="user")


def next_confirmation_number(db: Session, tenant_id: str, year: int) -> str:
    """PD-06: AX-YYYY-NNNNNN, numbered per firm and year."""
    numbers = db.scalars(select(Transaction.confirmation_number).where(
        Transaction.tenant_id == tenant_id, Transaction.confirmation_number.like(f"AX-{year}-%")))
    highest = max((int(m.group(2)) for n in numbers if n and (m := CONFIRMATION.match(n))), default=0)
    return f"AX-{year}-{highest + 1:06d}"


def next_step(tx: Transaction) -> str:
    return {TxStatus.UNDER_REVIEW: "suitability_review", TxStatus.SUBMITTED: "transmission",
            TxStatus.PENDING: "correct_and_resubmit" if tx.returned_at else "complete_and_validate",
            TxStatus.CLOSED: "none", TxStatus.TRANSMITTED: "carrier_processing"}.get(tx.status, "none")


# ---------------------------------------------------------------------------- submission (US-07)


def submit(db: Session, p: AnnxPrincipal, tx_id: str, idempotency_key: str | None = None) -> Transaction:
    tx = transactions.get(db, p, tx_id)
    if idempotency_key and tx.status != TxStatus.PENDING:  # BR-SUB-05: a repeated request has its effect once
        repeat = db.scalar(select(TxEvent).where(TxEvent.tenant_id == tx.tenant_id, TxEvent.transaction_id == tx.id,
                                                 TxEvent.kind == "submitted").order_by(TxEvent.position.desc())
                           .limit(1))
        if repeat is not None and repeat.detail.get("idempotency_key") == idempotency_key:
            transactions.record_attempt(db, tx, AttemptKind.SUBMIT, "repeated", p.user_id,
                                        reference=tx.confirmation_number, idempotency_key=idempotency_key,
                                        detail="same request again; it had already been submitted")
            return tx
    if tx.status != TxStatus.PENDING:
        raise ConflictError(f"a {tx.status.replace('_', ' ')} transaction cannot be submitted")
    if not p.can("transaction.submit", tx.business_unit_id):
        raise PermissionDenied("you cannot submit transactions in this business unit")
    run = validation.latest_run(db, tx)
    ok, why = validation.submittable(run, tx)
    if not ok:  # BR-SUB-01, PD-05
        raise ConflictError(f"cannot submit: {why}")
    stop = suitability.active_stop(db, tx.tenant_id) if run.review_required else None
    if run.review_required and stop is None:
        raise ConflictError("this case needs review but the firm has no active review stop")

    now = utcnow()
    if not tx.confirmation_number:  # BR-SUB-02; a resubmission after a decline keeps its number [Derived]
        tx.confirmation_number = next_confirmation_number(db, tx.tenant_id, now.year)
    tx.status = TxStatus.UNDER_REVIEW if stop else TxStatus.SUBMITTED  # BR-SUB-04
    tx.submitted_at, tx.submitted_by, tx.submitted_run_id = now, p.user_id, run.id
    tx.review_stop_id = stop.id if stop else None
    tx.updated_at = now
    db.flush()
    transactions._event(db, tx, "submitted", p.user_id, {
        "confirmation_number": tx.confirmation_number, "next_step": next_step(tx), "validation_run": run.id,
        "idempotency_key": idempotency_key, "review_stop": stop.name if stop else None})
    transactions.record_attempt(db, tx, AttemptKind.SUBMIT, "sent_to_review" if stop else "accepted", p.user_id,
                                reference=tx.confirmation_number, idempotency_key=idempotency_key,
                                detail=f"waiting at {stop.name}" if stop else "waiting for transmission")
    _audit(db, p, "annx.transaction.submitted", tx, {"confirmation_number": tx.confirmation_number,
                                                     "status": tx.status, "validation_run": run.id,
                                                     "review_reasons": run.review.get("reasons", [])})
    if stop:  # BR-NTF-01: arrival email to the reviewers of the case's unit
        reasons = "; ".join(run.review.get("reasons", []))
        notifications.notify(db, tx.tenant_id, notifications.holders(db, tx.tenant_id, "review.queue",
                                                                     tx.business_unit_id),
                             channel="email", kind="review_arrival", transaction_id=tx.id, exclude=p.user_id,
                             subject=f"New case at {stop.name}: {tx.confirmation_number} {tx.owner_name}",
                             body=f"{p.name} submitted {tx.carrier_product_code} {tx.product_name} "
                                  f"(premium ${tx.premium or 0:,.2f}). Suitability score {run.suitability_score}. "
                                  f"Why: {reasons}.")
    return tx


# ---------------------------------------------------------------------------- review (US-08, US-10)


def queue(db: Session, p: AnnxPrincipal) -> list[Transaction]:
    """LA-REV-01: cases waiting at the stop in the reviewer's business units, oldest first."""
    scope = p.units_for("review.queue")
    q = select(Transaction).where(Transaction.tenant_id == p.tenant_id, Transaction.status == TxStatus.UNDER_REVIEW)
    if scope is not None:
        q = q.where(Transaction.business_unit_id.in_(scope or {""}))
    return list(db.scalars(q.order_by(Transaction.submitted_at)))


def decide(db: Session, p: AnnxPrincipal, tx_id: str, outcome: str, comment: str) -> ReviewDecision:
    tx = transactions.get(db, p, tx_id)
    if outcome not in Outcome.__members__.values():
        raise ValidationFailed("the outcome is approve, decline or close")
    comment = (comment or "").strip()
    if len(comment) > MAX_COMMENT:  # BR-REV-03 / AC-REV-04
        raise ValidationFailed(f"comments are limited to {MAX_COMMENT:,} characters")
    if outcome != Outcome.APPROVE and not comment:
        raise ValidationFailed("say why: a decline or close needs a comment for the rep [Derived]")
    if tx.status != TxStatus.UNDER_REVIEW:
        raise ConflictError(f"a {tx.status.replace('_', ' ')} transaction is not waiting for review")
    if not p.can("review.decide", tx.business_unit_id):
        raise PermissionDenied("you cannot decide reviews in this business unit")
    if tx.submitted_by == p.user_id or tx.rep_user_id == p.user_id:
        raise PermissionDenied("you cannot review a case you wrote or submitted (PD-24)")
    now = utcnow()
    decision = ReviewDecision(tenant_id=tx.tenant_id, transaction_id=tx.id, review_stop_id=tx.review_stop_id,
                              validation_run_id=tx.submitted_run_id, outcome=outcome, comment=comment,
                              reviewer_id=p.user_id)
    db.add(decision)
    if outcome == Outcome.APPROVE:  # BR-REV-05: proceeds to transmission (increment 8)
        tx.status = TxStatus.SUBMITTED
    elif outcome == Outcome.DECLINE:  # BR-REV-04: back to the rep, editable
        tx.status, tx.returned_at = TxStatus.PENDING, now
    else:
        tx.status = TxStatus.CLOSED
    tx.updated_at = now
    db.flush()
    transactions._event(db, tx, f"review_{outcome}", p.user_id, {"comment": comment, "decision": decision.id})
    _audit(db, p, f"annx.review.{outcome}", tx, {"decision": decision.id, "comment": comment,
                                                 "confirmation_number": tx.confirmation_number})
    rep = db.get(User, tx.submitted_by or tx.rep_user_id)
    verb = {"approve": "approved", "decline": "declined", "close": "closed"}[outcome]
    notifications.notify(db, tx.tenant_id, [rep] if rep else [], channel="email", kind=f"review_{verb}",
                         transaction_id=tx.id,
                         subject=f"Case {tx.confirmation_number} {tx.owner_name} was {verb} at review",
                         body=(f"{p.name}: {comment}" if comment else f"Approved by {p.name}.")
                         + (" The case is back with you to correct, validate and resubmit."
                            if outcome == Outcome.DECLINE else ""))
    return decision


def decisions(db: Session, tx: Transaction) -> list[ReviewDecision]:
    return list(db.scalars(select(ReviewDecision).where(ReviewDecision.tenant_id == tx.tenant_id,
                                                        ReviewDecision.transaction_id == tx.id)
                           .order_by(ReviewDecision.created_at)))


# ---------------------------------------------------------------------------- dashboard


def dashboard(db: Session, p: AnnxPrincipal, now: datetime | None = None) -> dict:
    """A prototype view built only from documented data, by role (plan §7)."""
    out: dict = {}
    if p.partner_type == "distributor" and (p.can("status_of_business.view") or p.can("transaction.create")):
        scoped = transactions.search(db, p, statuses=[s.value for s in TxStatus if s != TxStatus.DELETED],
                                     limit=10_000)
        counts: dict[str, int] = {}
        for t in scoped:
            counts[t.status] = counts.get(t.status, 0) + 1
        out["status_counts"] = counts
        mine = [t for t in scoped if t.rep_user_id == p.user_id and t.status == TxStatus.PENDING]
        out["my_pending"] = len(mine)
        out["returned_to_me"] = [{"id": t.id, "confirmation_number": t.confirmation_number, "owner_name": t.owner_name}
                                 for t in mine if t.returned_at]
    if p.can("review.queue"):
        notifications.pending_review_alerts(db, p.tenant_id, now)
        waiting = queue(db, p)
        out["review_queue"] = {"count": len(waiting),
                               "oldest_submitted_at": waiting[0].submitted_at.isoformat() if waiting else None}
    if p.can("shelf.manage"):
        from annx.shelf import service as shelf  # local import keeps the review module light

        entries = shelf.shelf(db, p, "test")
        out["products_awaiting_activation"] = [f"{e.carrier_product_code}" for e in entries
                                               if e.carrier_available and (e.firm is None or e.firm.state == "off")]
    if p.can("profile.activate"):
        from annx.products import service as products

        out["carrier_scheduled_products"] = [f"{x.carrier_product_code} ({x.environment})" for x in
                                             products.product_profiles(db, p.tenant_id, status="scheduled")]
    from annx.transmission import service as transmission

    out["recent_rejects"] = [{"id": t.id, "confirmation_number": t.confirmation_number, "owner_name": t.owner_name,
                              "reject_code": t.reject_code, "reject_reason": t.reject_reason,
                              "rejected_at": t.rejected_at.isoformat()}
                             for t in transmission.recent_rejects(db, p)]  # PD-07
    if p.can("platform.operate"):
        out["awaiting_transmission"] = len(list(db.scalars(select(Transaction.id).where(
            Transaction.status == TxStatus.SUBMITTED))))
    out["unread_notifications"] = db.scalar(select(func.count()).select_from(Notification).where(
        Notification.tenant_id == p.tenant_id, Notification.recipient_id == p.user_id,
        Notification.read.is_(False))) or 0
    return out
