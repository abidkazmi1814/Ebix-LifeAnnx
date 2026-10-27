from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.modules.cases import service
from app.modules.cases.models import RequirementStatus
from app.modules.cases.schemas import (
    CaseCreate,
    CaseEventOut,
    CaseOut,
    CaseSummaryOut,
    CaseUpdate,
    RequirementCreate,
    RequirementOut,
    RequirementUpdate,
    TaskCreate,
    TaskOut,
    TaskUpdate,
)
from app.modules.identity.deps import require
from app.modules.identity.permissions import Perm, Principal

router = APIRouter(prefix="/cases", tags=["cases"])

reader = require(Perm.CASE_READ)


@router.get("", response_model=list[CaseSummaryOut])
def list_cases(
    status: str | None = None,
    product_type: str | None = None,
    q: str | None = None,
    limit: int = Query(100, le=500),
    offset: int = 0,
    principal: Principal = Depends(reader),
    db: Session = Depends(get_db),
) -> list[dict]:
    cases = service.list_cases(db, principal, status=status, product_type=product_type, q=q, limit=limit, offset=offset)
    return service.summarize(db, principal.tenant_id, cases)


@router.post("", response_model=CaseOut, status_code=201)
def create_case(
    body: CaseCreate, principal: Principal = Depends(require(Perm.CASE_EDIT)), db: Session = Depends(get_db)
) -> dict:
    case = service.create_case_for(db, principal, body)
    db.commit()
    return service.case_detail(db, case)


@router.get("/{case_id}", response_model=CaseOut)
def get_case(case_id: str, principal: Principal = Depends(reader), db: Session = Depends(get_db)) -> dict:
    return service.case_detail(db, service.get_case_for(db, principal, case_id))


@router.patch("/{case_id}", response_model=CaseOut)
def update_case(
    case_id: str,
    body: CaseUpdate,
    principal: Principal = Depends(require(Perm.CASE_EDIT)),
    db: Session = Depends(get_db),
) -> dict:
    case = service.get_case_for(db, principal, case_id)
    service.update_case_for(db, principal, case, body)
    db.commit()
    return service.case_detail(db, case)


@router.get("/{case_id}/timeline", response_model=list[CaseEventOut])
def timeline(case_id: str, principal: Principal = Depends(reader), db: Session = Depends(get_db)) -> list:
    return service.list_events(db, service.get_case_for(db, principal, case_id))


@router.get("/{case_id}/requirements", response_model=list[RequirementOut])
def requirements(case_id: str, principal: Principal = Depends(reader), db: Session = Depends(get_db)) -> list:
    case = service.get_case_for(db, principal, case_id)
    return [service.requirement_out(r) for r in service.list_requirements(db, case)]


@router.post("/{case_id}/requirements", response_model=RequirementOut, status_code=201)
def add_requirement(
    case_id: str,
    body: RequirementCreate,
    principal: Principal = Depends(require(Perm.TASK_MANAGE, Perm.CASE_READ_ALL)),
    db: Session = Depends(get_db),
) -> RequirementOut:
    case = service.get_case_for(db, principal, case_id)
    req = service.open_requirement(db, case, code=body.code, description=body.description, sla_days=body.sla_days,
                                   source="user", actor_id=principal.user_id)
    db.commit()
    return service.requirement_out(req)


@router.patch("/{case_id}/requirements/{req_id}", response_model=RequirementOut)
def update_requirement(
    case_id: str,
    req_id: str,
    body: RequirementUpdate,
    principal: Principal = Depends(require(Perm.TASK_MANAGE, Perm.CASE_READ_ALL)),
    db: Session = Depends(get_db),
) -> RequirementOut:
    case = service.get_case_for(db, principal, case_id)
    req = service.get_requirement(db, case, req_id)
    service.set_requirement_status(db, case, req, RequirementStatus(body.status), source="user",
                                   actor_id=principal.user_id)
    db.commit()
    return service.requirement_out(req)


@router.get("/{case_id}/tasks", response_model=list[TaskOut])
def tasks(
    case_id: str, status: str | None = None, principal: Principal = Depends(reader), db: Session = Depends(get_db)
) -> list:
    return service.list_tasks(db, service.get_case_for(db, principal, case_id), status)


@router.post("/{case_id}/tasks", response_model=TaskOut, status_code=201)
def create_task(
    case_id: str,
    body: TaskCreate,
    principal: Principal = Depends(require(Perm.TASK_MANAGE)),
    db: Session = Depends(get_db),
) -> object:
    case = service.get_case_for(db, principal, case_id)
    task = service.create_task(db, principal, case, body)
    db.commit()
    return task


@router.patch("/{case_id}/tasks/{task_id}", response_model=TaskOut)
def update_task(
    case_id: str,
    task_id: str,
    body: TaskUpdate,
    principal: Principal = Depends(require(Perm.TASK_MANAGE)),
    db: Session = Depends(get_db),
) -> object:
    case = service.get_case_for(db, principal, case_id)
    task = service.update_task(db, principal, case, task_id, body)
    db.commit()
    return task
