from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.modules.ai import service
from app.modules.identity.deps import require
from app.modules.identity.permissions import Perm, Principal

router = APIRouter(tags=["ai"])


class JobCreate(BaseModel):
    task: Literal["nigo_explain", "agent_message", "bi_quality_review"]
    case_id: str
    subject_id: str | None = Field(default=None, description="Rule run or review id; defaults to the latest")


class JobAccepted(BaseModel):
    job_id: str
    status: str


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    task: str
    subject_type: str
    subject_id: str
    case_id: str
    status: str
    provider: str | None
    model: str | None
    template_version: str | None
    attempts: int
    latency_ms: int | None
    input_fields: list
    result: dict | None
    errors: list
    requested_by: str
    created_at: datetime
    finished_at: datetime | None
    disposition: str | None
    disposition_reason: str | None
    disposed_by: str | None
    disposed_at: datetime | None


class DismissRequest(BaseModel):
    reason: str = Field(default="", max_length=2000)


@router.post("/ai/jobs", response_model=JobAccepted, status_code=202)
def create_job(
    body: JobCreate,
    request: Request,
    principal: Principal = Depends(require(Perm.AI_REQUEST)),
    db: Session = Depends(get_db),
) -> JobAccepted:
    job = service.create_job(db, principal, body.task, body.subject_id, body.case_id)
    db.commit()
    request.app.state.ai_runner.submit(job.id, job.tenant_id)
    return JobAccepted(job_id=job.id, status="queued")


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: str, principal: Principal = Depends(require(Perm.CASE_READ)), db: Session = Depends(get_db)):
    return service.get_job_for(db, principal, job_id)


@router.get("/cases/{case_id}/ai-jobs", response_model=list[JobOut])
def case_jobs(case_id: str, principal: Principal = Depends(require(Perm.CASE_READ)), db: Session = Depends(get_db)):
    return service.list_jobs(db, principal, case_id)


@router.post("/jobs/{job_id}/accept", response_model=JobOut)
def accept(job_id: str, principal: Principal = Depends(require(Perm.AI_DISPOSE)), db: Session = Depends(get_db)):
    job = service.dispose(db, principal, service.get_job_for(db, principal, job_id), True, None)
    db.commit()
    return job


@router.post("/jobs/{job_id}/dismiss", response_model=JobOut)
def dismiss(
    job_id: str,
    body: DismissRequest,
    principal: Principal = Depends(require(Perm.AI_DISPOSE)),
    db: Session = Depends(get_db),
):
    job = service.dispose(db, principal, service.get_job_for(db, principal, job_id), False, body.reason)
    db.commit()
    return job
