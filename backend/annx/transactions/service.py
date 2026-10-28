"""Transaction capture and Status of Business (SPEC FR-03, FR-04, §3.3, §3.5; LA-TXN-01…06, -08; LA-SOB-01…03;
US-03, US-04; BR-TXN-01…05).

Scope (FR-03, PD-22): a user sees the transactions of the business units where they hold `status_of_business.view`
(that unit and every unit below it), and always their own. Edit and delete follow the same unit scope with
`transaction.edit` / `transaction.delete`, and only while the transaction is Pending.
"""

from datetime import UTC, date, datetime, time

from sqlalchemy import String, cast, func, or_, select
from sqlalchemy.orm import Session

from annx import observability
from annx.identity import AnnxPrincipal
from annx.organization.models import BusinessUnit
from annx.products.models import ProductProfile
from annx.shelf import service as shelf
from annx.suitability import engine as suitability_engine
from annx.suitability import service as suitability
from annx.transactions import sections
from annx.transactions.models import SubmissionAttempt, Transaction, TxEvent, TxStatus, TxType, UserSetting
from app.core.db import get_scoped, utcnow
from app.core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationFailed
from app.modules.audit import service as audit
from app.modules.identity.models import User
from app.modules.rules.engine import age_on

EDITABLE = {TxStatus.PENDING}
SORTS = {"updated": Transaction.updated_at, "created": Transaction.created_at, "status": Transaction.status,
         "owner": Transaction.owner_name, "product": Transaction.carrier_product_code,
         "premium": Transaction.premium, "state": Transaction.state}


def _event(db: Session, tx: Transaction, kind: str, actor: str | None, detail: dict | None = None) -> None:
    position = db.scalar(select(func.count()).select_from(TxEvent).where(
        TxEvent.tenant_id == tx.tenant_id, TxEvent.transaction_id == tx.id)) or 0
    db.add(TxEvent(tenant_id=tx.tenant_id, transaction_id=tx.id, position=position, kind=kind, detail=detail or {},
                   actor_id=actor or None))
    if actor:
        tx.updated_by = actor  # the latest change on the record (DD-02); every change passes here
    db.flush()


def record_attempt(db: Session, tx: Transaction, kind: str, outcome: str, actor: str | None, *,
                   reference: str | None = None, detail: str | None = None,
                   idempotency_key: str | None = None) -> SubmissionAttempt:
    """One submission or transmission attempt, correlated with the request that made it (BR-07)."""
    attempt = SubmissionAttempt(tenant_id=tx.tenant_id, transaction_id=tx.id, kind=kind, outcome=outcome,
                                correlation_id=observability.current(), idempotency_key=idempotency_key,
                                reference=reference, detail=(detail or None) and detail[:500], actor_id=actor or None)
    db.add(attempt)
    db.flush()
    return attempt


def attempts(db: Session, tx: Transaction) -> list[SubmissionAttempt]:
    return list(db.scalars(select(SubmissionAttempt).where(SubmissionAttempt.tenant_id == tx.tenant_id,
                                                           SubmissionAttempt.transaction_id == tx.id)
                           .order_by(SubmissionAttempt.created_at)))


def _audit(db: Session, p: AnnxPrincipal, action: str, tx: Transaction, payload: dict) -> None:
    audit.record(db, tenant_id=p.tenant_id, action=action, entity_type="transaction", entity_id=tx.id,
                 payload=payload, actor_id=p.user_id or None, actor_kind="user" if p.user_id else "system")


# ---------------------------------------------------------------------------- scope and actions


def can_view(p: AnnxPrincipal, tx: Transaction) -> bool:
    """Own cases, cases in Status of Business scope, and cases a reviewer may review (read-only, BR-REV-01)."""
    return (tx.rep_user_id == p.user_id or p.can("status_of_business.view", tx.business_unit_id)
            or p.can("review.queue", tx.business_unit_id))


def allowed_actions(p: AnnxPrincipal, tx: Transaction) -> list[str]:
    """LA-SOB-02: the actions this user may take on this transaction in its current status."""
    out = ["view"]
    if tx.status in EDITABLE:
        if p.can("transaction.edit", tx.business_unit_id):
            out.append("edit")
        if p.can("transaction.delete", tx.business_unit_id):
            out.append("delete")
        if p.can("transaction.validate", tx.business_unit_id):
            out.append("validate")
        if p.can("attachment.manage", tx.business_unit_id):
            out.append("attach")
        if p.can("transaction.submit", tx.business_unit_id):
            out.append("submit")
    if (tx.status == TxStatus.UNDER_REVIEW and p.can("review.decide", tx.business_unit_id)
            and p.user_id not in (tx.rep_user_id, tx.submitted_by)):
        out.append("decide")
    return out


def get(db: Session, p: AnnxPrincipal, tx_id: str) -> Transaction:
    tx = get_scoped(db, Transaction, tx_id, p.tenant_id)
    if tx.status == TxStatus.DELETED and tx.rep_user_id != p.user_id and not p.can("audit.view"):
        raise NotFoundError("transaction not found")
    if not can_view(p, tx):
        raise NotFoundError("transaction not found")  # outside the user's scope looks the same as missing
    return tx


# ---------------------------------------------------------------------------- create, save, delete


def create(db: Session, p: AnnxPrincipal, *, state: str, carrier_code: str, product_code: str,
           transaction_type: str = TxType.NEW_BUSINESS, environment: str = "test",
           idempotency_key: str | None = None) -> tuple[Transaction, bool]:
    """Start a new application for a product offered to the rep (US-04, BR-TXN-01). Returns (transaction, created)."""
    if idempotency_key:  # EX-12: a repeated request has its effect once
        existing = db.scalar(select(Transaction).where(Transaction.tenant_id == p.tenant_id,
                                                       Transaction.idempotency_key == idempotency_key))
        if existing is not None:
            if existing.rep_user_id != p.user_id:
                raise ConflictError("this idempotency key was used by another user")
            return existing, False
    if transaction_type != TxType.NEW_BUSINESS:
        raise ValidationFailed("the MVP wizard starts new applications; additional premiums are Phase 2 (LA-TXN-07)")
    unit_id = p.home_unit_id
    if unit_id is None:
        raise ValidationFailed("you have no home business unit; ask your firm administrator to set one")
    if not p.can("transaction.create", unit_id):
        raise PermissionDenied("you cannot create transactions in your business unit")
    offered = {(c.available.carrier_code, c.available.profile.carrier_product_code): c
               for c in shelf.selection(db, p, env=environment, state=state, transaction_type=transaction_type,
                                        unit_id=unit_id)}
    choice = offered.get((carrier_code, product_code))
    if choice is None:
        raise ValidationFailed(f"{carrier_code} {product_code} is not available to your firm in {environment}")
    if choice.reasons:
        raise ValidationFailed(f"{product_code} cannot be offered: {'; '.join(choice.reasons)}",
                               {"reasons": choice.reasons})
    prof = choice.available.profile
    now = utcnow()
    tx = Transaction(tenant_id=p.tenant_id, environment=environment, transaction_type=transaction_type,
                     status=TxStatus.PENDING, rep_user_id=p.user_id, business_unit_id=unit_id, state=state,
                     carrier_code=carrier_code, carrier_product_code=product_code, product_profile_id=prof.id,
                     product_version=prof.version, product_name=prof.name, product_type=prof.product_type,
                     data={"producers": {"producers": [{"name": p.name, "user_id": p.user_id, "rep_code": None,
                                                        "split_percent": 100.0}]}},
                     data_version=1, last_section="plan", idempotency_key=idempotency_key, updated_at=now)
    db.add(tx)
    db.flush()
    _event(db, tx, "created", p.user_id, {"product": product_code, "version": prof.version, "state": state})
    _audit(db, p, "annx.transaction.created", tx, {"product": product_code, "version": prof.version,
                                                  "state": state, "environment": environment})
    return tx, True


def save_section(db: Session, p: AnnxPrincipal, tx_id: str, section: str, value: dict,
                 expected_version: int | None = None) -> Transaction:
    """Save one wizard section (LA-TXN-08). `expected_version` guards against overwriting a newer save."""
    tx = get(db, p, tx_id)
    if tx.status not in EDITABLE:
        raise ConflictError(f"a {tx.status.replace('_', ' ')} transaction cannot be edited (BR-TXN-03)")
    if not p.can("transaction.edit", tx.business_unit_id):
        raise PermissionDenied("you cannot edit transactions in this business unit")
    if expected_version is not None and expected_version != tx.data_version:
        raise ConflictError("the transaction was changed since you opened it; reload it and try again",
                            {"data_version": tx.data_version})
    cleaned = sections.clean(section, value)
    _check_against_product(db, tx, section, cleaned)
    if (tx.data or {}).get(section) == cleaned:
        return tx  # nothing changed: no new version
    tx.data = {**(tx.data or {}), section: cleaned}
    tx.data_version += 1
    tx.last_section = section
    tx.owner_name = sections.owner_name(tx.data)[:200]
    tx.premium = (tx.data.get("payments") or {}).get("premium")
    tx.updated_at = utcnow()
    db.flush()
    _event(db, tx, "saved", p.user_id, {"section": section, "data_version": tx.data_version})
    return tx


def _check_against_product(db: Session, tx: Transaction, section: str, value: dict) -> None:
    """Codes must come from the product the transaction was started on (the carrier's profile, read by id)."""
    definition = (db.get(ProductProfile, tx.product_profile_id) or ProductProfile(definition={})).definition or {}
    if section == "features":
        unknown = sorted(set(value["riders"]) - set(definition.get("riders", [])))
        if unknown:
            raise ValidationFailed(f"riders not offered with {tx.carrier_product_code}: {', '.join(unknown)}")
    if section == "allocations":
        codes = {a["code"] for a in definition.get("allocations", [])}
        unknown = sorted({a["code"] for a in value["allocations"]} - codes)
        if unknown:
            raise ValidationFailed(f"allocations not offered with {tx.carrier_product_code}: {', '.join(unknown)}")


def delete(db: Session, p: AnnxPrincipal, tx_id: str) -> Transaction:
    """BR-TXN-04: only a Pending transaction can be deleted. It is marked Deleted and kept (audit)."""
    tx = get(db, p, tx_id)
    if tx.status != TxStatus.PENDING:
        raise ConflictError(f"a {tx.status.replace('_', ' ')} transaction cannot be deleted")
    if not p.can("transaction.delete", tx.business_unit_id):
        raise PermissionDenied("you cannot delete transactions in this business unit")
    tx.status = TxStatus.DELETED
    tx.updated_at = utcnow()
    db.flush()
    _event(db, tx, "deleted", p.user_id)
    _audit(db, p, "annx.transaction.deleted", tx, {"product": tx.carrier_product_code})
    return tx


# ---------------------------------------------------------------------------- client questions (LA-TXN-03)


def facts(tx: Transaction, on: date | None = None) -> dict:
    """Transaction facts that question conditions may use (see suitability.engine.FACT_PATHS)."""
    on = on or utcnow().date()
    data = tx.data or {}
    parties = data.get("parties") or {}
    owner = parties.get("owner") or {}
    annuitant = owner if parties.get("annuitant_same_as_owner", True) else (parties.get("annuitant") or {})
    return {"transaction.type": tx.transaction_type, "product.type": tx.product_type,
            "product.code": tx.carrier_product_code, "state": tx.state,
            "owner.age": age_on(owner.get("dob"), on.isoformat()),
            "annuitant.age": age_on(annuitant.get("dob"), on.isoformat()),
            "premium": (data.get("payments") or {}).get("premium"),
            "plan": (data.get("plan") or {}).get("plan_type")}


def questions(db: Session, tx: Transaction) -> tuple[list, suitability_engine.Result]:
    """The firm's active questions and, for this transaction's facts and saved answers, which are shown and required."""
    answers = ((tx.data or {}).get("questions") or {}).get("answers") or {}
    result, _ = suitability.evaluate(db, tx.tenant_id, facts(tx), answers)
    return suitability.questions(db, tx.tenant_id, include_retired=False), result


# ---------------------------------------------------------------------------- Status of Business (LA-SOB-01)


def search(db: Session, p: AnnxPrincipal, *, statuses: list[str] | None = None, rep: str | None = None,
           date_from: date | None = None, date_to: date | None = None, q: str | None = None,
           sort: str = "updated", order: str = "desc", limit: int = 200,
           rejected: bool | None = None) -> list[Transaction]:
    if sort not in SORTS:
        raise ValidationFailed(f"sort by one of {', '.join(SORTS)}")
    stmt = select(Transaction).where(Transaction.tenant_id == p.tenant_id)
    scope = p.units_for("status_of_business.view")
    if scope is not None:
        stmt = stmt.where(or_(Transaction.business_unit_id.in_(scope or {""}), Transaction.rep_user_id == p.user_id))
    stmt = stmt.where(Transaction.status.in_(statuses) if statuses else Transaction.status != TxStatus.DELETED)
    if rep:
        stmt = stmt.where(Transaction.rep_user_id == rep)
    if rejected is not None:
        stmt = stmt.where(Transaction.rejected_at.is_not(None) if rejected else Transaction.rejected_at.is_(None))
    if date_from:
        stmt = stmt.where(Transaction.created_at >= datetime.combine(date_from, time.min, tzinfo=UTC))
    if date_to:
        stmt = stmt.where(Transaction.created_at <= datetime.combine(date_to, time.max, tzinfo=UTC))
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(or_(func.lower(Transaction.owner_name).like(like),
                              func.lower(Transaction.carrier_product_code).like(like),
                              func.lower(Transaction.product_name).like(like),
                              func.lower(func.coalesce(Transaction.confirmation_number, "")).like(like),
                              func.lower(cast(Transaction.id, String)).like(like)))
    col = SORTS[sort]
    stmt = stmt.order_by(col.desc() if order == "desc" else col.asc(), Transaction.id)
    return list(db.scalars(stmt.limit(limit)))


def names(db: Session, tenant_id: str, txs: list[Transaction]) -> tuple[dict[str, str], dict[str, str]]:
    user_ids = {t.rep_user_id for t in txs}
    users = dict(db.execute(select(User.id, User.name).where(User.tenant_id == tenant_id,
                                                             User.id.in_(user_ids or {""}))).all())
    units = dict(db.execute(select(BusinessUnit.id, BusinessUnit.name)
                            .where(BusinessUnit.tenant_id == tenant_id)).all())
    return users, units


def timeline(db: Session, tx: Transaction) -> list[TxEvent]:
    return list(db.scalars(select(TxEvent).where(TxEvent.tenant_id == tx.tenant_id, TxEvent.transaction_id == tx.id)
                           .order_by(TxEvent.position)))


# ---------------------------------------------------------------------------- user settings (LA-SOB-03)

SETTING_KEYS = {"status_of_business.columns", "status_of_business.sort"}


def get_setting(db: Session, p: AnnxPrincipal, key: str) -> dict | None:
    row = db.scalar(select(UserSetting).where(UserSetting.tenant_id == p.tenant_id, UserSetting.user_id == p.user_id,
                                              UserSetting.key == key))
    return row.value if row else None


def put_setting(db: Session, p: AnnxPrincipal, key: str, value: dict) -> dict:
    if key not in SETTING_KEYS:
        raise ValidationFailed(f"unknown setting {key!r}")
    if len(str(value)) > 4000:
        raise ValidationFailed("setting is too large")
    row = db.scalar(select(UserSetting).where(UserSetting.tenant_id == p.tenant_id, UserSetting.user_id == p.user_id,
                                              UserSetting.key == key))
    if row is None:
        row = UserSetting(tenant_id=p.tenant_id, user_id=p.user_id, key=key, value=value)
        db.add(row)
    else:
        row.value = value
    db.flush()
    return row.value
