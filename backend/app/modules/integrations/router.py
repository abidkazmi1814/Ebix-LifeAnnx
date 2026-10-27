from fastapi import APIRouter, Depends, Request, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.core.errors import ValidationFailed
from app.modules.identity.deps import require
from app.modules.identity.permissions import Perm, Principal
from app.modules.integrations import service
from app.modules.integrations.schemas import (
    CaseUpsert,
    CaseUpsertOut,
    DeadLetterOut,
    ImportBatchOut,
    ImportResultOut,
)

router = APIRouter(prefix="/integrations", tags=["integrations"])
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
writer = require(Perm.INTEGRATION_WRITE)


@router.put("/cases/{partner_ref}", response_model=CaseUpsertOut)
def upsert_case(
    partner_ref: str,
    body: CaseUpsert,
    response: Response,
    principal: Principal = Depends(writer),
    db: Session = Depends(get_db),
) -> CaseUpsertOut:
    case, created, changed = service.upsert_case(db, principal, partner_ref, body)
    db.commit()
    response.status_code = 201 if created else 200
    return CaseUpsertOut(case_id=case.id, case_number=case.case_number, partner_ref=partner_ref, created=created,
                         changed_sections=changed, data_version=case.data_version)


@router.post("/status-events/import", response_model=ImportResultOut)
async def import_status_events(
    request: Request,
    file: UploadFile | None = None,
    principal: Principal = Depends(writer),
    db: Session = Depends(get_db),
) -> ImportResultOut:
    """Accepts multipart/form-data (field `file`) or a raw text/csv body."""
    if file is not None:
        raw, filename = await file.read(MAX_UPLOAD_BYTES + 1), file.filename or "upload.csv"
    else:
        raw, filename = await request.body(), "body.csv"
    if len(raw) > MAX_UPLOAD_BYTES:
        raise ValidationFailed("file is larger than 5 MB")
    if not raw.strip():
        raise ValidationFailed("empty CSV")
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValidationFailed("CSV must be UTF-8") from exc
    batch, dead = service.import_status_csv(db, principal, content, filename)
    db.commit()
    return ImportResultOut(
        batch_id=batch.id, filename=batch.filename, rows_total=batch.rows_total, applied=batch.applied,
        duplicates=batch.duplicates, dead_lettered=batch.dead_lettered,
        dead_letters=[DeadLetterOut.model_validate(d) for d in dead],
    )


@router.get("/dead-letters", response_model=list[DeadLetterOut])
def dead_letters(
    include_resolved: bool = False, principal: Principal = Depends(writer), db: Session = Depends(get_db)
) -> list:
    return service.list_dead_letters(db, principal, include_resolved)


@router.get("/imports", response_model=list[ImportBatchOut])
def imports(principal: Principal = Depends(writer), db: Session = Depends(get_db)) -> list:
    return service.list_batches(db, principal)
