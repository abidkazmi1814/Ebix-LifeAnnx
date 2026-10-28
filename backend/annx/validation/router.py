from datetime import datetime

from fastapi import APIRouter, Depends, File, Form, Response, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal, get_annx_principal
from annx.shelf.service import user_names
from annx.transactions import service as transactions
from annx.transactions.router import sob_user
from annx.validation import engine, service
from annx.validation.documents import KINDS
from app.core.deps import get_db
from app.core.errors import ValidationFailed

router = APIRouter(tags=["validation and documents"])


class Finding(BaseModel):
    code: str
    source: str
    field: str
    section: str
    message: str


class ValidationOut(BaseModel):
    id: str
    data_version: int
    passed: bool
    errors: list[Finding]
    warnings: list[Finding]
    suitability_score: int
    review_required: bool
    review: dict
    rule_versions: dict
    facts_hash: str
    validated_on: str
    created_at: datetime
    actor_name: str


class DocumentOut(BaseModel):
    id: str
    kind: str
    label: str
    filename: str
    data_version: int
    size: int
    sha256: str
    created_at: datetime
    current: bool


class ValidationState(BaseModel):
    latest: ValidationOut | None
    can_submit: bool
    submit_blocked_because: str
    documents: list[DocumentOut]


class AttachmentOut(BaseModel):
    id: str
    requirement: str | None
    filename: str
    content_type: str
    size: int
    sha256: str
    uploaded_by_name: str
    created_at: datetime


class RequirementOut(BaseModel):
    code: str
    label: str
    reason: str
    complete: bool


class AttachmentsOut(BaseModel):
    requirements: list[RequirementOut]
    attachments: list[AttachmentOut]
    can_change: bool


def _run_out(db: Session, p: AnnxPrincipal, run) -> ValidationOut:  # noqa: ANN001
    names = user_names(db, p.tenant_id, {run.actor_id})
    return ValidationOut(id=run.id, data_version=run.data_version, passed=run.passed, errors=run.errors,
                         warnings=run.warnings, suitability_score=run.suitability_score,
                         review_required=run.review_required, review=run.review, rule_versions=run.rule_versions,
                         facts_hash=run.facts_hash, validated_on=run.validated_on, created_at=run.created_at,
                         actor_name=names.get(run.actor_id or "", "System"))


def _state(db: Session, p: AnnxPrincipal, tx) -> ValidationState:  # noqa: ANN001
    run = service.latest_run(db, tx)
    ok, why = service.submittable(run, tx)
    docs = service.document_list(db, tx)
    newest = {}
    for d in docs:  # newest first
        newest.setdefault(d.kind, d.id)
    return ValidationState(
        latest=_run_out(db, p, run) if run else None, can_submit=ok, submit_blocked_because=why,
        documents=[DocumentOut(id=d.id, kind=d.kind, label=KINDS[d.kind], filename=d.filename,
                               data_version=d.data_version, size=d.size, sha256=d.sha256, created_at=d.created_at,
                               current=newest[d.kind] == d.id and d.data_version == tx.data_version) for d in docs])


@router.post("/transactions/{tx_id}/validate", response_model=ValidationState)
def validate(tx_id: str, p: AnnxPrincipal = Depends(sob_user), db: Session = Depends(get_db)) -> ValidationState:
    """Run validation (US-05): completeness, carrier rules, firm restrictions, suitability. On a pass, the documents
    are generated."""
    report = service.completeness_report(db, transactions.get(db, p, tx_id))
    if report["missing"]:  # user decision 2026-10-28: Validate waits for every required entry
        raise ValidationFailed(f"Complete the required information first: {len(report['missing'])} item(s) "
                               f"missing", {"missing": report["missing"]})
    run, _ = service.validate(db, p, tx_id)
    db.commit()
    return _state(db, p, transactions.get(db, p, tx_id))


class CompletenessIn(BaseModel):
    section: str
    value: dict


@router.get("/transactions/{tx_id}/completeness")
def completeness(tx_id: str, p: AnnxPrincipal = Depends(sob_user), db: Session = Depends(get_db)) -> dict:
    """Required entries of the saved application and which are still missing (nothing is saved)."""
    return service.completeness_report(db, transactions.get(db, p, tx_id))


@router.post("/transactions/{tx_id}/completeness")
def completeness_of_draft(tx_id: str, body: CompletenessIn, p: AnnxPrincipal = Depends(sob_user),
                          db: Session = Depends(get_db)) -> dict:
    """The same for an unsaved draft of one section, checked while the user types (nothing is saved)."""
    return service.completeness_report(db, transactions.get(db, p, tx_id), body.section, body.value)


@router.get("/transactions/{tx_id}/validation", response_model=ValidationState)
def validation_state(tx_id: str, p: AnnxPrincipal = Depends(sob_user),
                     db: Session = Depends(get_db)) -> ValidationState:
    return _state(db, p, transactions.get(db, p, tx_id))


@router.get("/transactions/{tx_id}/validations", response_model=list[ValidationOut])
def validation_history(tx_id: str, p: AnnxPrincipal = Depends(sob_user),
                       db: Session = Depends(get_db)) -> list[ValidationOut]:
    return [_run_out(db, p, r) for r in service.runs(db, transactions.get(db, p, tx_id))]


@router.get("/documents/{doc_id}")
def download_document(doc_id: str, p: AnnxPrincipal = Depends(get_annx_principal),
                      db: Session = Depends(get_db)) -> Response:
    doc = service.get_document(db, p, doc_id)
    return Response(doc.content, media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{doc.filename}"',
                             "X-Content-SHA256": doc.sha256})


def _attachments(db: Session, p: AnnxPrincipal, tx) -> AttachmentsOut:  # noqa: ANN001
    files = service.attachments(db, tx)
    names = user_names(db, p.tenant_id, {a.uploaded_by for a in files})
    have = {a.requirement for a in files}
    return AttachmentsOut(
        requirements=[RequirementOut(code=r.code, label=r.label, reason=r.reason, complete=r.code in have)
                      for r in engine.requirements(tx.data or {})],
        attachments=[AttachmentOut(id=a.id, requirement=a.requirement, filename=a.filename,
                                   content_type=a.content_type, size=a.size, sha256=a.sha256,
                                   uploaded_by_name=names.get(a.uploaded_by or "", ""), created_at=a.created_at)
                     for a in files],
        can_change=tx.status == "pending" and p.can("attachment.manage", tx.business_unit_id))


@router.get("/transactions/{tx_id}/attachments", response_model=AttachmentsOut)
def list_attachments(tx_id: str, p: AnnxPrincipal = Depends(sob_user), db: Session = Depends(get_db)) -> AttachmentsOut:
    return _attachments(db, p, transactions.get(db, p, tx_id))


@router.post("/transactions/{tx_id}/attachments", response_model=AttachmentsOut, status_code=201)
async def add_attachment(tx_id: str, file: UploadFile = File(...), requirement: str | None = Form(None),
                         p: AnnxPrincipal = Depends(sob_user), db: Session = Depends(get_db)) -> AttachmentsOut:
    content = await file.read(service.MAX_ATTACHMENT + 1)
    service.add_attachment(db, p, tx_id, file.filename or "", file.content_type or "", content, requirement)
    db.commit()
    return _attachments(db, p, transactions.get(db, p, tx_id))


@router.get("/attachments/{attachment_id}")
def download_attachment(attachment_id: str, p: AnnxPrincipal = Depends(get_annx_principal),
                        db: Session = Depends(get_db)) -> Response:
    a, _ = service.get_attachment(db, p, attachment_id)
    return Response(a.content, media_type=a.content_type,
                    headers={"Content-Disposition": f'attachment; filename="{a.filename}"'})


@router.delete("/attachments/{attachment_id}", response_model=AttachmentsOut)
def remove_attachment(attachment_id: str, p: AnnxPrincipal = Depends(sob_user),
                      db: Session = Depends(get_db)) -> AttachmentsOut:
    a = service.remove_attachment(db, p, attachment_id)
    db.commit()
    return _attachments(db, p, transactions.get(db, p, a.transaction_id))
