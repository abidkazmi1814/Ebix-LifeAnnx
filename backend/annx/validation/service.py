"""Validate a transaction, record the run, generate documents on a pass, and manage attachments
(SPEC FR-05, FR-08, §3.3 steps 5.1–5.4; LA-VAL-01…08; LA-DOC-01…04; US-05; BR-VAL-01…07).
"""

import hashlib
import json
from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal
from annx.organization.models import BusinessUnit
from annx.products.models import ProductProfile
from annx.shelf import restrictions as rst
from annx.shelf import service as shelf
from annx.shelf.models import ShelfState
from annx.suitability import service as suitability
from annx.transactions import sections
from annx.transactions import service as transactions
from annx.transactions.models import Transaction, TxStatus
from annx.validation import documents, engine
from annx.validation.models import Attachment, Document, ValidationRun
from app.core.db import get_scoped, utcnow
from app.core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationFailed
from app.modules.audit import service as audit

MAX_ATTACHMENT = 5 * 1024 * 1024
ATTACHMENT_TYPES = {"application/pdf": ".pdf", "image/png": ".png", "image/jpeg": ".jpg"}


def _product(db: Session, tx: Transaction) -> ProductProfile:
    return db.get(ProductProfile, tx.product_profile_id) or ProductProfile(definition={}, version="?")


def _rule_versions(db: Session, tx: Transaction, prof: ProductProfile, in_force: list) -> dict:
    groups = suitability.groups(db, tx.tenant_id, include_retired=False)
    stop = suitability.active_stop(db, tx.tenant_id)
    return {
        "product_profile": {"id": prof.id, "version": prof.version, "rules": [r["code"] for r in
                                                                             (prof.definition or {}).get("rules", [])]},
        "restrictions": sorted(f"{r.series_id}:v{r.version}" for r in in_force),
        "question_groups": sorted(f"{g.code}:v{g.version}" for g in groups),
        "questions": sorted(f"{q.code}:v{q.version}" for q in suitability.questions(db, tx.tenant_id, False)),
        "review_stop": f"{stop.code}:v{stop.version}" if stop else None,
    }


def shelf_findings(db: Session, tx: Transaction) -> list[dict]:
    """The firm may switch a product off after an application was started (PRD gap assessment EC-07): the product
    must still be switched on for the application's business unit when it is validated, as it was when it was
    chosen (BR-TXN-01)."""
    settings = shelf.current_settings(db, tx.tenant_id, tx.environment).get((tx.carrier_code,
                                                                             tx.carrier_product_code), {})
    parents = dict(db.execute(select(BusinessUnit.id, BusinessUnit.parent_id)
                              .where(BusinessUnit.tenant_id == tx.tenant_id)).all())
    state, _ = shelf.state_for_unit(settings, tx.business_unit_id, parents)
    if state == ShelfState.ON:
        return []
    return [engine.finding("SHELF-OFF", "firm_restriction", "application.product",
                           f"{tx.carrier_product_code} {tx.product_name} is no longer switched on for this business "
                           f"unit in {tx.environment}; the firm switched it off after this application was started")]


def completeness_report(db: Session, tx: Transaction, section: str | None = None, value: dict | None = None) -> dict:
    """What the application still needs before it can be validated: required entries (completeness rules and the
    client questions the firm requires), and, for a draft of one section, entries that are not valid. Nothing is
    saved or recorded; with `section` and `value` the unsaved draft of that section is checked in place."""
    data, invalid = dict(tx.data or {}), []
    if section is not None:
        try:
            data[section] = sections.clean(section, value or {})
        except ValidationFailed as exc:
            invalid = [engine.finding("FORMAT", "application", e["field"], e["message"])
                       for e in (exc.details or {}).get("errors", [])] or [
                engine.finding("FORMAT", "application", section, str(exc))]
    definition = _product(db, tx).definition or {}
    on = utcnow().date()
    missing = engine.completeness(data, definition, on)
    draft = SimpleNamespace(data=data, transaction_type=tx.transaction_type, product_type=tx.product_type,
                            carrier_product_code=tx.carrier_product_code, state=tx.state)
    answers = (data.get("questions") or {}).get("answers") or {}
    result, _ = suitability.evaluate(db, tx.tenant_id, transactions.facts(draft, on), answers)
    missing += engine.suitability_findings(result)[0]  # required client questions not answered
    required = engine.required_fields(data, definition) + [f"questions.answers.{c}" for c in result.required]
    return {"complete": not missing and not invalid, "required": required, "missing": missing, "invalid": invalid}


def evaluate(db: Session, tx: Transaction) -> dict:
    """The validation result without saving it (same inputs, same result — BR-VAL-05)."""
    on = utcnow().date()  # PD-12: restrictions in force on the validation date
    data = tx.data or {}
    prof = _product(db, tx)
    definition = prof.definition or {}

    errors = engine.completeness(data, definition, on)
    c_err, c_warn, skipped = engine.carrier_rules(definition.get("rules", []),
                                                  engine.carrier_facts(data, tx.state))
    errors += c_err
    warnings = list(c_warn)
    rules = rst.effective(db, tx.tenant_id, tx.carrier_code, tx.carrier_product_code, on)
    errors += engine.restriction_findings(rules, engine.restriction_facts(data, tx.transaction_type, tx.state, on))
    errors += shelf_findings(db, tx)
    answers = (data.get("questions") or {}).get("answers") or {}
    result, stop = suitability.evaluate(db, tx.tenant_id, transactions.facts(tx, on), answers)
    s_err, s_warn = engine.suitability_findings(result)
    errors += s_err
    warnings += s_warn
    have = {a.requirement for a in attachments(db, tx) if a.requirement}
    for req in engine.requirements(data):  # PD-08: a missing required attachment is a warning
        if req.code not in have:
            warnings.append(engine.finding(f"ATT-{req.code}", "application", "attachments",
                                      f"{req.label} is not attached yet ({req.reason})"))

    in_force = rst.in_force(db, tx.tenant_id, on)
    facts_hash = hashlib.sha256(json.dumps({"data": data, "state": tx.state, "on": on.isoformat(),
                                            "product": prof.id}, sort_keys=True, default=str).encode()).hexdigest()
    return {
        "passed": not errors,
        "errors": errors,
        "warnings": warnings,
        "suitability_score": result.score,
        "review_required": result.review_required,
        "review": {"stop": {"id": stop.id, "name": stop.name} if stop and result.review_required else None,
                   "reasons": result.reasons,
                   "groups": [g.__dict__ for g in result.groups], "skipped_carrier_rules": skipped},
        "rule_versions": _rule_versions(db, tx, prof, in_force),
        "facts_hash": facts_hash,
        "validated_on": on.isoformat(),
    }


def validate(db: Session, p: AnnxPrincipal, tx_id: str) -> tuple[ValidationRun, list[Document]]:
    tx = transactions.get(db, p, tx_id)
    if tx.status != TxStatus.PENDING:
        raise ConflictError(f"a {tx.status.replace('_', ' ')} transaction is not validated again")
    if not p.can("transaction.validate", tx.business_unit_id):
        raise PermissionDenied("you cannot validate transactions in this business unit")
    out = evaluate(db, tx)
    run = ValidationRun(tenant_id=tx.tenant_id, transaction_id=tx.id, data_version=tx.data_version,
                        actor_id=p.user_id or None, **out)
    db.add(run)
    tx.suitability_score = out["suitability_score"]
    db.flush()
    docs = documents.generate(db, tx, run, _product(db, tx)) if run.passed else []  # BR-VAL-06
    transactions._event(db, tx, "validated", p.user_id, {
        "passed": run.passed, "errors": len(run.errors), "warnings": len(run.warnings),
        "suitability_score": run.suitability_score, "review_required": run.review_required,
        "documents": [d.kind for d in docs], "data_version": tx.data_version})
    audit.record(db, tenant_id=tx.tenant_id, action="annx.transaction.validated", entity_type="transaction",
                 entity_id=tx.id, payload={"run": run.id, "passed": run.passed,
                                           "errors": [e["code"] for e in run.errors],
                                           "warnings": [w["code"] for w in run.warnings],
                                           "suitability_score": run.suitability_score,
                                           "review_required": run.review_required, "facts_hash": run.facts_hash,
                                           "rule_versions": run.rule_versions},
                 actor_id=p.user_id or None, actor_kind="user")
    return run, docs


def latest_run(db: Session, tx: Transaction) -> ValidationRun | None:
    return db.scalar(select(ValidationRun).where(ValidationRun.tenant_id == tx.tenant_id,
                                                 ValidationRun.transaction_id == tx.id)
                     .order_by(ValidationRun.created_at.desc(), ValidationRun.data_version.desc()).limit(1))


def runs(db: Session, tx: Transaction) -> list[ValidationRun]:
    return list(db.scalars(select(ValidationRun).where(ValidationRun.tenant_id == tx.tenant_id,
                                                       ValidationRun.transaction_id == tx.id)
                           .order_by(ValidationRun.created_at.desc())))


def submittable(run: ValidationRun | None, tx: Transaction) -> tuple[bool, str]:
    """US-05 / PD-05: Submit needs a passing validation of the current data."""
    if run is None:
        return False, "validate the application first"
    if run.data_version != tx.data_version:
        return False, "the application changed since it was validated; validate it again"
    if tx.returned_at and run.created_at <= tx.returned_at:
        return False, "the case came back from review; correct it and validate it again"
    if not run.passed:
        return False, f"validation found {len(run.errors)} error(s)"
    return True, ""


# ---------------------------------------------------------------------------- documents


def document_list(db: Session, tx: Transaction) -> list[Document]:
    return list(db.scalars(select(Document).where(Document.tenant_id == tx.tenant_id,
                                                  Document.transaction_id == tx.id)
                           .order_by(Document.created_at.desc(), Document.kind)))


def get_document(db: Session, p: AnnxPrincipal, doc_id: str) -> Document:
    doc = get_scoped(db, Document, doc_id, p.tenant_id)
    transactions.get(db, p, doc.transaction_id)  # scope check
    return doc


# ---------------------------------------------------------------------------- attachments (LA-DOC-04)


def attachments(db: Session, tx: Transaction) -> list[Attachment]:
    return list(db.scalars(select(Attachment).where(Attachment.tenant_id == tx.tenant_id,
                                                    Attachment.transaction_id == tx.id,
                                                    Attachment.removed.is_(False))
                           .order_by(Attachment.created_at)))


def _can_attach(p: AnnxPrincipal, tx: Transaction) -> None:
    if tx.status != TxStatus.PENDING:
        raise ConflictError(f"attachments of a {tx.status.replace('_', ' ')} transaction cannot change")
    if not p.can("attachment.manage", tx.business_unit_id):
        raise PermissionDenied("you cannot manage attachments in this business unit")


def add_attachment(db: Session, p: AnnxPrincipal, tx_id: str, filename: str, content_type: str, content: bytes,
                   requirement: str | None) -> Attachment:
    tx = transactions.get(db, p, tx_id)
    _can_attach(p, tx)
    if content_type not in ATTACHMENT_TYPES:
        raise ValidationFailed("attach a PDF, PNG or JPEG file")
    if not content:
        raise ValidationFailed("the file is empty")
    if len(content) > MAX_ATTACHMENT:
        raise ValidationFailed("attachments are limited to 5 MB")
    signature = {"application/pdf": b"%PDF", "image/png": b"\x89PNG", "image/jpeg": b"\xff\xd8"}[content_type]
    if not content.startswith(signature):
        raise ValidationFailed("the file content does not match its type")
    codes = {r.code for r in engine.requirements(tx.data or {})}
    if requirement and requirement not in codes:
        raise ValidationFailed(f"this application does not need {requirement}")
    a = Attachment(tenant_id=tx.tenant_id, transaction_id=tx.id, requirement=requirement or None,
                   filename=filename[:200] or f"attachment{ATTACHMENT_TYPES[content_type]}", content_type=content_type,
                   content=content, sha256=hashlib.sha256(content).hexdigest(), size=len(content),
                   uploaded_by=p.user_id or None)
    db.add(a)
    db.flush()
    transactions._event(db, tx, "attachment_added", p.user_id, {"filename": a.filename, "requirement": requirement})
    audit.record(db, tenant_id=tx.tenant_id, action="annx.attachment.added", entity_type="transaction",
                 entity_id=tx.id, payload={"attachment": a.id, "filename": a.filename, "sha256": a.sha256,
                                           "requirement": requirement}, actor_id=p.user_id or None, actor_kind="user")
    return a


def get_attachment(db: Session, p: AnnxPrincipal, attachment_id: str) -> tuple[Attachment, Transaction]:
    a = get_scoped(db, Attachment, attachment_id, p.tenant_id)
    if a.removed:
        raise NotFoundError("attachment not found")
    return a, transactions.get(db, p, a.transaction_id)


def remove_attachment(db: Session, p: AnnxPrincipal, attachment_id: str) -> Attachment:
    a, tx = get_attachment(db, p, attachment_id)
    _can_attach(p, tx)
    a.removed = True
    db.flush()
    transactions._event(db, tx, "attachment_removed", p.user_id, {"filename": a.filename})
    audit.record(db, tenant_id=tx.tenant_id, action="annx.attachment.removed", entity_type="transaction",
                 entity_id=tx.id, payload={"attachment": a.id, "filename": a.filename},
                 actor_id=p.user_id or None, actor_kind="user")
    return a
