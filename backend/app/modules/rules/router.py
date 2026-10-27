from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.core.errors import NotFoundError
from app.modules.cases import service as cases
from app.modules.cases.schemas import SubmitOut, SubmitRequest, TaskOut, TasksFromFindingsOut
from app.modules.identity.deps import require
from app.modules.identity.permissions import Perm, Principal
from app.modules.rules import service
from app.modules.rules.models import RuleRun
from app.modules.rules.schemas import RuleSetCreate, RuleSetDetailOut, RuleSetOut, RunOut

router = APIRouter(tags=["rules"])


def _set_out(rs, count: int) -> RuleSetOut:
    return RuleSetOut.model_validate(rs).model_copy(update={"rule_count": count})


def _run_out(db: Session, case, run: RuleRun) -> RunOut:
    return RunOut.model_validate(run).model_copy(update={"is_current": service.is_current(db, case, run)})


# ---------------------------------------------------------------------------- rule sets


@router.get("/rule-sets", response_model=list[RuleSetOut])
def list_rule_sets(principal: Principal = Depends(require(Perm.RULESET_VIEW)), db: Session = Depends(get_db)) -> list:
    return [_set_out(rs, n) for rs, n in service.list_rule_sets(db, principal.tenant_id)]


@router.get("/rule-sets/{rule_set_id}", response_model=RuleSetDetailOut)
def get_rule_set(
    rule_set_id: str, principal: Principal = Depends(require(Perm.RULESET_VIEW)), db: Session = Depends(get_db)
) -> RuleSetDetailOut:
    rs, rules = service.get_rule_set(db, principal.tenant_id, rule_set_id)
    return RuleSetDetailOut.model_validate({**_set_out(rs, len(rules)).model_dump(), "rules": rules})


@router.post("/rule-sets", response_model=RuleSetOut, status_code=201)
def create_rule_set(
    body: RuleSetCreate, principal: Principal = Depends(require(Perm.RULESET_MANAGE)), db: Session = Depends(get_db)
) -> RuleSetOut:
    rs = service.create_rule_set(db, principal, body)
    db.commit()
    return _set_out(rs, len(body.rules))


@router.post("/rule-sets/{rule_set_id}/activate", response_model=RuleSetOut)
def activate_rule_set(
    rule_set_id: str, principal: Principal = Depends(require(Perm.RULESET_MANAGE)), db: Session = Depends(get_db)
) -> RuleSetOut:
    rs = service.activate_rule_set(db, principal, rule_set_id)
    db.commit()
    _, rules = service.get_rule_set(db, principal.tenant_id, rs.id)
    return _set_out(rs, len(rules))


# ---------------------------------------------------------------------------- readiness on a case


@router.post("/cases/{case_id}/readiness-checks", response_model=RunOut, status_code=201)
def run_check(
    case_id: str, principal: Principal = Depends(require(Perm.RULES_RUN)), db: Session = Depends(get_db)
) -> RunOut:
    case = cases.get_case_for(db, principal, case_id)
    run = service.run_readiness_for(db, principal, case)
    db.commit()
    return _run_out(db, case, run)


@router.get("/cases/{case_id}/readiness-checks/latest", response_model=RunOut)
def latest(
    case_id: str, principal: Principal = Depends(require(Perm.CASE_READ)), db: Session = Depends(get_db)
) -> RunOut:
    case = cases.get_case_for(db, principal, case_id)
    run = service.latest_run(db, case)
    if run is None:
        raise NotFoundError("no readiness check has been run for this case")
    return _run_out(db, case, run)


@router.get("/cases/{case_id}/readiness-checks", response_model=list[RunOut])
def history(
    case_id: str, principal: Principal = Depends(require(Perm.CASE_READ)), db: Session = Depends(get_db)
) -> list:
    case = cases.get_case_for(db, principal, case_id)
    return [_run_out(db, case, r) for r in service.list_runs(db, case)]


class FromFindingsRequest(BaseModel):
    run_id: str | None = None  # defaults to the latest run


@router.post("/cases/{case_id}/tasks/from-findings", response_model=TasksFromFindingsOut, status_code=201)
def tasks_from_findings(
    case_id: str,
    body: FromFindingsRequest | None = None,
    principal: Principal = Depends(require(Perm.TASK_MANAGE)),
    db: Session = Depends(get_db),
) -> TasksFromFindingsOut:
    case = cases.get_case_for(db, principal, case_id)
    run = service.get_run(db, case, body.run_id) if body and body.run_id else service.latest_run(db, case)
    if run is None:
        raise NotFoundError("run a readiness check first")
    created, skipped = cases.create_tasks_from_findings(db, principal, case, service.finding_refs(run))
    db.commit()
    return TasksFromFindingsOut(created=[TaskOut.model_validate(t) for t in created], skipped_existing=skipped)


@router.post("/cases/{case_id}/submit", response_model=SubmitOut)
def submit(
    case_id: str,
    body: SubmitRequest | None = None,
    principal: Principal = Depends(require(Perm.CASE_SUBMIT)),
    db: Session = Depends(get_db),
) -> SubmitOut:
    case = cases.get_case_for(db, principal, case_id)
    run = service.current_readiness(db, principal, case)
    snap = service.snapshot(run)
    db.commit()  # keep the readiness run even if the gate rejects the submission
    overridden = cases.submit_case(db, principal, case, snap, body.override_reason if body else None)
    db.commit()
    return SubmitOut(
        case_id=case.id, status=case.status, submitted_at=case.submitted_at, readiness_run_id=run.id,
        score=run.score, open_blockers=snap.blocker_codes, overridden=overridden,
    )
