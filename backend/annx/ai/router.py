from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from annx.ai import service
from annx.ai.models import AIOutput
from annx.identity import AnnxPrincipal, get_annx_principal
from annx.shelf.service import user_names
from annx.transactions import service as transactions
from app.core.deps import get_db

router = APIRouter(tags=["AI assistance"])


class AIOutputOut(BaseModel):
    id: str
    transaction_id: str
    task: str
    status: str
    generated_by: str | None
    ai_generated: bool
    label: str
    output: dict
    provider: str
    model: str
    prompt_version: str
    input_sha256: str
    attempts: int
    errors: list
    requested_by_name: str
    created_at: datetime
    disposition: str | None
    disposition_reason: str
    disposed_by_name: str
    disposed_at: datetime | None


class ActionIn(BaseModel):
    action: str
    reason: str = Field("", max_length=1000)


def _out(db: Session, p: AnnxPrincipal, rows: list[AIOutput]) -> list[AIOutputOut]:
    names = user_names(db, p.tenant_id, {r.requested_by for r in rows} | {r.disposed_by for r in rows})
    return [AIOutputOut(id=r.id, transaction_id=r.transaction_id, task=r.task, status=r.status,
                        generated_by=r.generated_by, ai_generated=r.generated_by == "ai", label=r.label,
                        output=r.output, provider=r.provider, model=r.model, prompt_version=r.prompt_version,
                        input_sha256=r.input_sha256, attempts=r.attempts, errors=r.errors,
                        requested_by_name=names.get(r.requested_by, ""), created_at=r.created_at,
                        disposition=r.disposition, disposition_reason=r.disposition_reason,
                        disposed_by_name=names.get(r.disposed_by or "", ""), disposed_at=r.disposed_at)
            for r in rows]


def _start(task: str, tx_id: str, request: Request, background: BackgroundTasks, p: AnnxPrincipal,
           db: Session) -> AIOutputOut:
    out, payload, allowed = service.request(db, p, tx_id, task)
    db.commit()
    background.add_task(service.run_job, request.app.state.db.sessionmaker, request.app.state.ai_provider, out.id,
                        payload, allowed)
    return _out(db, p, [out])[0]


@router.post("/transactions/{tx_id}/ai/nigo-explanation", response_model=AIOutputOut, status_code=202)
def nigo_explanation(tx_id: str, request: Request, background: BackgroundTasks,
                     p: AnnxPrincipal = Depends(get_annx_principal), db: Session = Depends(get_db)) -> AIOutputOut:
    """US-06: explain the latest validation results. Returns a Queued output; poll GET /ai-outputs/{id}."""
    return _start("nigo_explanation", tx_id, request, background, p, db)


@router.post("/transactions/{tx_id}/ai/suitability-review", response_model=AIOutputOut, status_code=202)
def suitability_review(tx_id: str, request: Request, background: BackgroundTasks,
                       p: AnnxPrincipal = Depends(get_annx_principal), db: Session = Depends(get_db)) -> AIOutputOut:
    """US-09: documentation review for a case at the review stop. Returns a Queued output; poll it."""
    return _start("documentation_review", tx_id, request, background, p, db)


@router.get("/ai-outputs/{output_id}", response_model=AIOutputOut)
def get_output(output_id: str, p: AnnxPrincipal = Depends(get_annx_principal),
               db: Session = Depends(get_db)) -> AIOutputOut:
    return _out(db, p, [service.get(db, p, output_id)])[0]


@router.get("/transactions/{tx_id}/ai-outputs", response_model=list[AIOutputOut])
def list_outputs(tx_id: str, p: AnnxPrincipal = Depends(get_annx_principal),
                 db: Session = Depends(get_db)) -> list[AIOutputOut]:
    return _out(db, p, service.outputs(db, transactions.get(db, p, tx_id)))


@router.post("/ai-outputs/{output_id}/actions", response_model=AIOutputOut)
def act(output_id: str, body: ActionIn, p: AnnxPrincipal = Depends(get_annx_principal),
        db: Session = Depends(get_db)) -> AIOutputOut:
    """LA-AI-06: accept, or dismiss with a reason."""
    out = service.dispose(db, p, output_id, body.action, body.reason)
    db.commit()
    return _out(db, p, [out])[0]
