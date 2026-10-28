from datetime import date

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal, get_annx_principal, require_action
from annx.products.models import ProductProfile
from annx.shelf.service import user_names
from annx.suitability import service as suitability
from annx.transactions import sections, service
from annx.transactions.models import Transaction
from annx.transactions.schemas import (
    AttemptOut,
    EventOut,
    ProductFacts,
    SectionSave,
    TxCreate,
    TxDetail,
    TxQuestion,
    TxQuestions,
    TxSummary,
)
from app.core.deps import get_db
from app.core.errors import PermissionDenied

router = APIRouter(tags=["transactions"])
creator = require_action("transaction.create")
SOB_ACTIONS = ("status_of_business.view", "transaction.create")


def sob_user(p: AnnxPrincipal = Depends(get_annx_principal)) -> AnnxPrincipal:
    if not any(p.can(a) for a in SOB_ACTIONS):
        raise PermissionDenied("Status of Business needs 'status_of_business.view' or 'transaction.create'")
    return p


def _summaries(db: Session, p: AnnxPrincipal, txs: list[Transaction]) -> list[TxSummary]:
    users, units = service.names(db, p.tenant_id, txs)
    return [TxSummary(id=t.id, status=t.status, transaction_type=t.transaction_type, environment=t.environment,
                      state=t.state, carrier_code=t.carrier_code, carrier_product_code=t.carrier_product_code,
                      product_name=t.product_name, product_type=t.product_type, product_version=t.product_version,
                      owner_name=t.owner_name, premium=t.premium, confirmation_number=t.confirmation_number,
                      rep_user_id=t.rep_user_id, rep_name=users.get(t.rep_user_id, ""),
                      business_unit_id=t.business_unit_id, business_unit_name=units.get(t.business_unit_id, ""),
                      last_section=t.last_section, data_version=t.data_version, created_at=t.created_at,
                      updated_at=t.updated_at, submitted_at=t.submitted_at,
                      returned=t.status == "pending" and t.returned_at is not None,
                      transmitted_at=t.transmitted_at, rejected_at=t.rejected_at, reject_code=t.reject_code,
                      reject_reason=t.reject_reason,
                      actions=service.allowed_actions(p, t)) for t in txs]


def _detail(db: Session, p: AnnxPrincipal, tx: Transaction) -> TxDetail:
    definition = (db.get(ProductProfile, tx.product_profile_id) or ProductProfile(definition={})).definition or {}
    saved = set((tx.data or {}).keys())
    editor = user_names(db, p.tenant_id, {tx.updated_by}).get(tx.updated_by or "") or (
        "Another organization" if tx.updated_by else None)
    return TxDetail(**_summaries(db, p, [tx])[0].model_dump(), updated_by_name=editor, data=tx.data or {},
                    sections=[{"id": s, "label": sections.SECTION_LABELS[s], "saved": s in saved}
                              for s in sections.SECTIONS],
                    product=ProductFacts(riders=definition.get("riders", []),
                                         allocations=definition.get("allocations", []),
                                         issue_age=definition.get("issue_age"), premium=definition.get("premium")))


@router.get("/transactions", response_model=list[TxSummary])
def status_of_business(status: list[str] | None = Query(None), rep: str | None = Query(None),
                       date_from: date | None = Query(None, alias="from"),
                       date_to: date | None = Query(None, alias="to"),
                       q: str | None = Query(None, max_length=100), sort: str = Query("updated"),
                       order: str = Query("desc", pattern="^(asc|desc)$"), rejected: bool | None = Query(None),
                       p: AnnxPrincipal = Depends(sob_user),
                       db: Session = Depends(get_db)) -> list[TxSummary]:
    """Status of Business (LA-SOB-01): the transactions in the user's scope, filtered and sorted."""
    txs = service.search(db, p, statuses=status, rep=rep, date_from=date_from, date_to=date_to, q=q, sort=sort,
                         order=order, rejected=rejected)
    return _summaries(db, p, txs)


@router.post("/transactions", response_model=TxDetail, status_code=201)
def create(body: TxCreate, response: Response, idempotency_key: str | None = Header(None, max_length=80),
           p: AnnxPrincipal = Depends(creator), db: Session = Depends(get_db)) -> TxDetail:
    tx, created = service.create(db, p, state=body.state, carrier_code=body.carrier_code,
                                 product_code=body.product_code, transaction_type=body.transaction_type,
                                 environment=body.environment, idempotency_key=idempotency_key)
    db.commit()
    if not created:
        response.status_code = 200
    return _detail(db, p, tx)


@router.get("/transactions/{tx_id}", response_model=TxDetail)
def get_transaction(tx_id: str, p: AnnxPrincipal = Depends(sob_user), db: Session = Depends(get_db)) -> TxDetail:
    return _detail(db, p, service.get(db, p, tx_id))


@router.patch("/transactions/{tx_id}", response_model=TxDetail)
def save_section(tx_id: str, body: SectionSave, p: AnnxPrincipal = Depends(sob_user),
                 db: Session = Depends(get_db)) -> TxDetail:
    tx = service.save_section(db, p, tx_id, body.section, body.value, body.expected_version)
    db.commit()
    return _detail(db, p, tx)


@router.delete("/transactions/{tx_id}", response_model=TxSummary)
def delete(tx_id: str, p: AnnxPrincipal = Depends(sob_user), db: Session = Depends(get_db)) -> TxSummary:
    tx = service.delete(db, p, tx_id)
    db.commit()
    return _summaries(db, p, [tx])[0]


@router.get("/transactions/{tx_id}/timeline", response_model=list[EventOut])
def timeline(tx_id: str, p: AnnxPrincipal = Depends(sob_user), db: Session = Depends(get_db)) -> list[EventOut]:
    tx = service.get(db, p, tx_id)
    events = service.timeline(db, tx)
    users = user_names(db, p.tenant_id, {e.actor_id for e in events})
    return [EventOut(kind=e.kind, detail=e.detail, actor_id=e.actor_id,
                     actor_name=users.get(e.actor_id or "", "System"), created_at=e.created_at) for e in events]


@router.get("/transactions/{tx_id}/attempts", response_model=list[AttemptOut])
def attempts(tx_id: str, p: AnnxPrincipal = Depends(sob_user), db: Session = Depends(get_db)) -> list[AttemptOut]:
    """Submission and transmission attempts with their outcome and correlation ID (BR-07)."""
    tx = service.get(db, p, tx_id)
    rows = service.attempts(db, tx)
    users = user_names(db, p.tenant_id, {a.actor_id for a in rows})
    return [AttemptOut(kind=a.kind, outcome=a.outcome, reference=a.reference, detail=a.detail,
                       correlation_id=a.correlation_id, actor_name=users.get(a.actor_id or "", "System"),
                       created_at=a.created_at) for a in rows]


@router.get("/transactions/{tx_id}/questions", response_model=TxQuestions)
def questions(tx_id: str, p: AnnxPrincipal = Depends(sob_user), db: Session = Depends(get_db)) -> TxQuestions:
    """The firm's client questions for this transaction: which are shown and required now (LA-TXN-03)."""
    tx = service.get(db, p, tx_id)
    qs, result = service.questions(db, tx)
    groups = {g.id: g.name for g in suitability.groups(db, p.tenant_id)}
    return TxQuestions(facts=service.facts(tx), questions=[
        TxQuestion(code=q.code, group=groups.get(q.group_id, ""), text=q.text, help_text=q.help_text, kind=q.kind,
                   options=q.options, shown=q.code in result.shown, required=q.code in result.required) for q in qs])


@router.get("/me/settings/{key}")
def get_setting(key: str, p: AnnxPrincipal = Depends(get_annx_principal), db: Session = Depends(get_db)) -> dict:
    return {"key": key, "value": service.get_setting(db, p, key)}


@router.put("/me/settings/{key}")
def put_setting(key: str, value: dict, p: AnnxPrincipal = Depends(get_annx_principal),
                db: Session = Depends(get_db)) -> dict:
    out = service.put_setting(db, p, key, value)
    db.commit()
    return {"key": key, "value": out}
