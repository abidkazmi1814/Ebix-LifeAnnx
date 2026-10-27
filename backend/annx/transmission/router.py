from datetime import datetime

from fastapi import APIRouter, Depends, Request, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal, get_annx_principal, require_action
from annx.transmission import service
from app.core.deps import get_db
from app.core.errors import ValidationFailed

router = APIRouter(tags=["transmission (simulated)"])
operator = require_action("platform.operate")


class OutboundOut(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    run_id: str
    filename: str
    carrier_code: str
    distributor_code: str
    record_count: int
    sha256: str
    path: str
    created_at: datetime


class OutboundDetail(OutboundOut):
    content: str


class RunOut(BaseModel):
    run_id: str | None
    files: list[OutboundOut]
    transmitted: int


class InboundOut(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    filename: str
    sha256: str
    status: str
    matched: int
    problems: list
    created_at: datetime


@router.post("/transmission/runs", response_model=RunOut, status_code=201)
def run(request: Request, p: AnnxPrincipal = Depends(operator), db: Session = Depends(get_db)) -> RunOut:
    """Simulated DTCC cycle (PD-26): every Submitted case is written to an application file and becomes
    Transmitted."""
    files = service.run_transmission(db, p, request.app.state.settings.outbox_dir)
    db.commit()
    return RunOut(run_id=files[0].run_id if files else None, files=[OutboundOut.model_validate(f) for f in files],
                  transmitted=sum(f.record_count for f in files))


@router.get("/transmission/outbound", response_model=list[OutboundOut])
def outbound(p: AnnxPrincipal = Depends(get_annx_principal), db: Session = Depends(get_db)) -> list:
    return service.outbound_files(db, p)


@router.get("/transmission/outbound/{file_id}", response_model=OutboundDetail)
def outbound_detail(file_id: str, p: AnnxPrincipal = Depends(get_annx_principal),
                    db: Session = Depends(get_db)) -> object:
    return service.outbound_file(db, p, file_id)


@router.get("/transmission/outbound/{file_id}/sample-reject")
def sample_reject(file_id: str, p: AnnxPrincipal = Depends(operator), db: Session = Depends(get_db)) -> dict:
    """A synthetic reject file for this outbound file, to try the import."""
    return service.sample_reject(service.outbound_file(db, p, file_id))


@router.post("/transmission/inbound", response_model=InboundOut, status_code=201)
async def upload_rejects(request: Request, file: UploadFile | None = None, p: AnnxPrincipal = Depends(operator),
                         db: Session = Depends(get_db)) -> object:
    """Upload a reject file (multipart field `file`, or a raw JSON body)."""
    if file is not None:
        raw, name = await file.read(service.MAX_REJECT_FILE + 1), file.filename or "rejects.json"
    else:
        raw, name = await request.body(), request.headers.get("X-Filename", "rejects.json")
    if not raw.strip():
        raise ValidationFailed("empty file")
    inbound = service.import_rejects(db, p, name, raw)
    db.commit()
    return inbound


@router.get("/transmission/inbound", response_model=list[InboundOut])
def inbound(p: AnnxPrincipal = Depends(operator), db: Session = Depends(get_db)) -> list:
    return service.inbound_files(db, p)

