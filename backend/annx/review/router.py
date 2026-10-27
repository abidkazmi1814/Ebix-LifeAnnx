from datetime import datetime

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal, get_annx_principal, require_action
from annx.review import notifications, service
from annx.shelf.service import user_names
from annx.transactions import service as transactions
from annx.transactions.router import _summaries, sob_user
from annx.transactions.schemas import TxSummary
from annx.validation.models import ValidationRun
from app.core.deps import get_db

router = APIRouter(tags=["submission and review"])
reviewer = require_action("review.queue")


class SubmitOut(BaseModel):
    id: str
    status: str
    confirmation_number: str
    next_step: str
    review_stop: str | None


class QueueItem(TxSummary):
    suitability_score: int | None
    review_reasons: list[str]
    warnings: int


class DecisionIn(BaseModel):
    outcome: str
    comment: str = Field("", max_length=8000)


class DecisionOut(BaseModel):
    id: str
    outcome: str
    comment: str
    reviewer_id: str
    reviewer_name: str
    created_at: datetime


class NotificationOut(BaseModel):
    id: str
    channel: str
    kind: str
    subject: str
    body: str
    recipient_email: str
    transaction_id: str | None
    read: bool
    created_at: datetime


@router.post("/transactions/{tx_id}/submit", response_model=SubmitOut)
def submit(tx_id: str, idempotency_key: str | None = Header(None, max_length=80), p: AnnxPrincipal = Depends(sob_user),
           db: Session = Depends(get_db)) -> SubmitOut:
    """US-07: submit a validated application; returns the confirmation number and next step (SPEC §9)."""
    tx = service.submit(db, p, tx_id, idempotency_key)
    db.commit()
    stop = None
    if tx.review_stop_id:
        from annx.suitability.models import ReviewStop

        s = db.get(ReviewStop, tx.review_stop_id)
        stop = s.name if s else None
    return SubmitOut(id=tx.id, status=tx.status, confirmation_number=tx.confirmation_number or "",
                     next_step=service.next_step(tx), review_stop=stop)


@router.get("/review-queue", response_model=list[QueueItem])
def review_queue(p: AnnxPrincipal = Depends(reviewer), db: Session = Depends(get_db)) -> list[QueueItem]:
    txs = service.queue(db, p)
    out = []
    for t, summary in zip(txs, _summaries(db, p, txs), strict=True):
        run = db.get(ValidationRun, t.submitted_run_id) if t.submitted_run_id else None
        out.append(QueueItem(**summary.model_dump(), suitability_score=t.suitability_score,
                             review_reasons=(run.review.get("reasons", []) if run else []),
                             warnings=len(run.warnings) if run else 0))
    return out


def _decisions(db: Session, p: AnnxPrincipal, rows: list) -> list[DecisionOut]:
    names = user_names(db, p.tenant_id, {r.reviewer_id for r in rows})
    return [DecisionOut(id=r.id, outcome=r.outcome, comment=r.comment, reviewer_id=r.reviewer_id,
                        reviewer_name=names.get(r.reviewer_id, ""), created_at=r.created_at) for r in rows]


@router.post("/transactions/{tx_id}/decisions", response_model=DecisionOut, status_code=201)
def decide(tx_id: str, body: DecisionIn, p: AnnxPrincipal = Depends(reviewer),
           db: Session = Depends(get_db)) -> DecisionOut:
    d = service.decide(db, p, tx_id, body.outcome, body.comment)
    db.commit()
    return _decisions(db, p, [d])[0]


@router.get("/transactions/{tx_id}/decisions", response_model=list[DecisionOut])
def list_decisions(tx_id: str, p: AnnxPrincipal = Depends(sob_user), db: Session = Depends(get_db)) -> list:
    return _decisions(db, p, service.decisions(db, transactions.get(db, p, tx_id)))


@router.get("/notifications", response_model=list[NotificationOut])
def my_notifications(unread: bool = Query(False), p: AnnxPrincipal = Depends(get_annx_principal),
                     db: Session = Depends(get_db)) -> list:
    return notifications.mine(db, p, unread_only=unread)


@router.post("/notifications/{notification_id}/read")
def read_one(notification_id: str, p: AnnxPrincipal = Depends(get_annx_principal),
             db: Session = Depends(get_db)) -> dict:
    n = notifications.mark_read(db, p, notification_id)
    db.commit()
    return {"marked": n}


@router.post("/notifications/read-all")
def read_all(p: AnnxPrincipal = Depends(get_annx_principal), db: Session = Depends(get_db)) -> dict:
    n = notifications.mark_read(db, p)
    db.commit()
    return {"marked": n}


@router.get("/dashboard")
def dashboard(p: AnnxPrincipal = Depends(get_annx_principal), db: Session = Depends(get_db)) -> dict:
    out = service.dashboard(db, p)
    db.commit()  # pending-review reminders and automatic shelf activations raised while reading
    return out
