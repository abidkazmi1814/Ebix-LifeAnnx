"""Case workspace: cases, timeline, requirements, tasks and the submission gate.

Other modules use these functions; they never query case tables directly. This module does
not import the rules module: callers pass a ReadinessSnapshot into `submit_case`.
"""

import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_scoped, utcnow
from app.core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationFailed
from app.modules.audit import service as audit
from app.modules.cases.models import (
    EDITABLE_STATUSES,
    SUBMITTABLE_STATUSES,
    Case,
    CaseEvent,
    CaseStatus,
    Requirement,
    RequirementStatus,
    Task,
    TaskStatus,
    product_line,
)
from app.modules.cases.schemas import CaseCreate, CaseUpdate, RequirementOut, TaskCreate, TaskUpdate
from app.modules.identity import service as identity
from app.modules.identity.permissions import Perm, Principal, Role

MIN_OVERRIDE_REASON = 10


@dataclass(frozen=True)
class ReadinessSnapshot:
    """What the submit gate needs from a readiness check (produced by the rules module)."""

    run_id: str
    score: int
    blocker_codes: list[str]
    data_version: int


@dataclass(frozen=True)
class FindingRef:
    rule_code: str
    rule_version: int
    severity: str
    field: str
    message: str
    fix: str
    owner: str


# ---------------------------------------------------------------------------- cases


def get_case(db: Session, tenant_id: str, case_id: str) -> Case:
    """System access (jobs, integrations). User-facing code must use get_case_for."""
    return get_scoped(db, Case, case_id, tenant_id)


def get_case_for(db: Session, principal: Principal, case_id: str) -> Case:
    case = get_scoped(db, Case, case_id, principal.tenant_id)
    if not principal.has(Perm.CASE_READ_ALL) and case.advisor_user_id != principal.user_id:
        # Same answer as "does not exist": advisors cannot probe for other advisors' cases.
        raise NotFoundError("Case not found")
    return case


def find_by_partner_ref(db: Session, tenant_id: str, partner_ref: str) -> Case | None:
    return db.scalar(select(Case).where(Case.tenant_id == tenant_id, Case.partner_ref == partner_ref))


def find_by_number(db: Session, tenant_id: str, case_number: str) -> Case | None:
    return db.scalar(select(Case).where(Case.tenant_id == tenant_id, Case.case_number == case_number))


def _new_case_number(db: Session, tenant_id: str) -> str:
    while True:
        number = f"LX-{secrets.randbelow(900000) + 100000}"
        if find_by_number(db, tenant_id, number) is None:
            return number


def create_case(
    db: Session,
    tenant_id: str,
    data: CaseCreate,
    *,
    advisor_user_id: str,
    actor_id: str | None,
    source: str = "user",
) -> Case:
    advisor = identity.get_user(db, tenant_id, advisor_user_id)
    if advisor.role != Role.ADVISOR.value:
        raise ValidationFailed("advisor_user_id must reference an advisor")
    number = data.case_number or _new_case_number(db, tenant_id)
    if find_by_number(db, tenant_id, number):
        raise ConflictError(f"case number {number} already exists")
    if data.partner_ref and find_by_partner_ref(db, tenant_id, data.partner_ref):
        raise ConflictError(f"partner_ref {data.partner_ref} already exists")
    case = Case(
        tenant_id=tenant_id,
        case_number=number,
        partner_ref=data.partner_ref,
        product_type=data.product_type.value,
        product_name=data.product_name,
        carrier_name=data.carrier_name,
        advisor_user_id=advisor.id,
        app_data=dict(data.app_data),
    )
    db.add(case)
    db.flush()
    add_event(db, case, "case.created", source, f"Case {number} created", actor_id=actor_id)
    audit.record(
        db, tenant_id=tenant_id, action="case.created", entity_type="case", entity_id=case.id,
        payload={"case_number": number, "product_type": case.product_type, "source": source},
        actor_id=actor_id, actor_kind="user" if source == "user" else source,
    )
    return case


def create_case_for(db: Session, principal: Principal, data: CaseCreate) -> Case:
    if not principal.has(Perm.CASE_EDIT):
        raise PermissionDenied("not allowed to create cases")
    if principal.is_advisor:
        if data.advisor_user_id not in (None, principal.user_id):
            raise PermissionDenied("advisors can only create their own cases")
        advisor_id = principal.user_id
    else:
        if not data.advisor_user_id:
            raise ValidationFailed("advisor_user_id is required")
        advisor_id = data.advisor_user_id
    return create_case(db, principal.tenant_id, data, advisor_user_id=advisor_id, actor_id=principal.user_id)


def apply_case_data(
    db: Session,
    case: Case,
    *,
    app_data: dict | None = None,
    product_name: str | None = None,
    carrier_name: str | None = None,
    source: str,
    actor_id: str | None,
) -> list[str]:
    """Shallow-merge top-level app_data sections. Returns the changed section names."""
    changed: list[str] = []
    if product_name is not None and product_name != case.product_name:
        case.product_name, changed = product_name, [*changed, "product_name"]
    if carrier_name is not None and carrier_name != case.carrier_name:
        case.carrier_name, changed = carrier_name, [*changed, "carrier_name"]
    if app_data:
        merged = dict(case.app_data)
        for key, value in app_data.items():
            if merged.get(key) != value:
                merged[key] = value
                changed.append(f"app_data.{key}")
        case.app_data = merged  # reassign so the JSON column is marked dirty
    if changed:
        case.data_version += 1
        add_event(db, case, "case.updated", source, f"Updated {', '.join(changed)}",
                  detail={"sections": changed}, actor_id=actor_id)
        # Audit section names only: application values contain personal data.
        audit.record(
            db, tenant_id=case.tenant_id, action="case.updated", entity_type="case", entity_id=case.id,
            payload={"sections": changed, "data_version": case.data_version, "source": source},
            actor_id=actor_id, actor_kind="user" if source == "user" else source,
        )
    return changed


def update_case_for(db: Session, principal: Principal, case: Case, data: CaseUpdate) -> Case:
    if not principal.has(Perm.CASE_EDIT):
        raise PermissionDenied("not allowed to edit cases")
    if CaseStatus(case.status) not in EDITABLE_STATUSES:
        raise ConflictError(f"case is {case.status}; only draft or NIGO cases can be edited")
    apply_case_data(
        db, case, app_data=data.app_data, product_name=data.product_name, carrier_name=data.carrier_name,
        source="user", actor_id=principal.user_id,
    )
    return case


def set_status(
    db: Session,
    case: Case,
    status: CaseStatus,
    *,
    source: str,
    actor_id: str | None = None,
    carrier_status: str | None = None,
    occurred_at: datetime | None = None,
    detail: dict | None = None,
) -> None:
    previous = case.status
    case.status = status.value
    if carrier_status is not None:
        case.carrier_status = carrier_status
    summary = f"Status {previous} → {status.value}" + (f" (carrier: {carrier_status})" if carrier_status else "")
    add_event(db, case, "case.status_changed", source, summary,
              detail={"from": previous, "to": status.value, "carrier_status": carrier_status, **(detail or {})},
              actor_id=actor_id, occurred_at=occurred_at)
    audit.record(
        db, tenant_id=case.tenant_id, action="case.status_changed", entity_type="case", entity_id=case.id,
        payload={"from": previous, "to": status.value, "carrier_status": carrier_status, "source": source},
        actor_id=actor_id, actor_kind="user" if source == "user" else source,
    )


def submit_case(
    db: Session, principal: Principal, case: Case, readiness: ReadinessSnapshot, override_reason: str | None
) -> bool:
    """Submission gate. Returns True when submitted through a blocker override.

    Submission marks the case ready in LifeAnnx; it does not transmit anything to a carrier.
    """
    if not principal.has(Perm.CASE_SUBMIT):
        raise PermissionDenied("not allowed to submit cases")
    if CaseStatus(case.status) not in SUBMITTABLE_STATUSES:
        raise ConflictError(f"case is {case.status} and cannot be submitted")
    if readiness.data_version != case.data_version:
        raise ConflictError("readiness check is stale; run it again before submitting")

    reason = (override_reason or "").strip()
    overridden = False
    if readiness.blocker_codes:
        if not reason:
            raise ConflictError(
                f"{len(readiness.blocker_codes)} open blocker(s) prevent submission",
                {"open_blockers": readiness.blocker_codes, "readiness_run_id": readiness.run_id},
            )
        if not principal.has(Perm.CASE_SUBMIT_OVERRIDE):
            raise PermissionDenied("only a case manager can override open blockers")
        if len(reason) < MIN_OVERRIDE_REASON:
            raise ValidationFailed(f"override reason must be at least {MIN_OVERRIDE_REASON} characters")
        overridden = True

    case.submitted_at = utcnow()
    case.submitted_by = principal.user_id
    case.submit_override_reason = reason if overridden else None
    set_status(db, case, CaseStatus.SUBMITTED, source="user", actor_id=principal.user_id,
               detail={"readiness_run_id": readiness.run_id, "score": readiness.score,
                       "overridden": overridden})
    audit.record_by(
        db, principal, "case.submitted_with_override" if overridden else "case.submitted", "case", case.id,
        {
            "readiness_run_id": readiness.run_id,
            "score": readiness.score,
            "open_blockers": readiness.blocker_codes,
            "override_reason": reason if overridden else None,
        },
    )
    return overridden


def client_name(case: Case) -> str:
    data = case.app_data or {}
    for party in ("insured", "owner", "annuitant"):
        name = (data.get(party) or {}).get("name")
        if name:
            return name
    return ""


def list_cases(
    db: Session,
    principal: Principal,
    *,
    status: str | None = None,
    product_type: str | None = None,
    q: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Case]:
    query = select(Case).where(Case.tenant_id == principal.tenant_id)
    if not principal.has(Perm.CASE_READ_ALL):
        query = query.where(Case.advisor_user_id == principal.user_id)
    if status:
        query = query.where(Case.status == status)
    if product_type:
        query = query.where(Case.product_type == product_type)
    if q:
        like = f"%{q.lower()}%"
        query = query.where(func.lower(Case.case_number).like(like) | func.lower(Case.partner_ref).like(like))
    return list(db.scalars(query.order_by(Case.updated_at.desc()).limit(limit).offset(offset)))


def summarize(db: Session, tenant_id: str, cases: list[Case], now: datetime | None = None) -> list[dict]:
    now = now or utcnow()
    ids = [c.id for c in cases]
    open_reqs: dict[str, int] = {}
    overdue: dict[str, int] = {}
    open_tasks: dict[str, int] = {}
    if ids:
        for case_id, due_at in db.execute(
            select(Requirement.case_id, Requirement.due_at).where(
                Requirement.tenant_id == tenant_id,
                Requirement.case_id.in_(ids),
                Requirement.status == RequirementStatus.OPEN.value,
            )
        ):
            open_reqs[case_id] = open_reqs.get(case_id, 0) + 1
            if due_at < now:
                overdue[case_id] = overdue.get(case_id, 0) + 1
        open_tasks = dict(
            db.execute(
                select(Task.case_id, func.count())
                .where(Task.tenant_id == tenant_id, Task.case_id.in_(ids), Task.status == TaskStatus.OPEN.value)
                .group_by(Task.case_id)
            ).all()
        )
    names = identity.user_names(db, tenant_id, {c.advisor_user_id for c in cases})
    return [
        {
            "id": c.id,
            "case_number": c.case_number,
            "partner_ref": c.partner_ref,
            "product_type": c.product_type,
            "product_line": product_line(c.product_type),
            "product_name": c.product_name,
            "carrier_name": c.carrier_name,
            "status": c.status,
            "carrier_status": c.carrier_status,
            "advisor_user_id": c.advisor_user_id,
            "advisor_name": names.get(c.advisor_user_id, ""),
            "client_name": client_name(c),
            "open_requirements": open_reqs.get(c.id, 0),
            "overdue_requirements": overdue.get(c.id, 0),
            "open_tasks": open_tasks.get(c.id, 0),
            "updated_at": c.updated_at,
        }
        for c in cases
    ]


def case_detail(db: Session, case: Case) -> dict:
    (summary,) = summarize(db, case.tenant_id, [case])
    return {
        **summary,
        "app_data": case.app_data,
        "data_version": case.data_version,
        "submitted_at": case.submitted_at,
        "submitted_by": case.submitted_by,
        "submit_override_reason": case.submit_override_reason,
        "created_at": case.created_at,
    }


# ---------------------------------------------------------------------------- timeline


def add_event(
    db: Session,
    case: Case,
    type: str,
    source: str,
    summary: str,
    *,
    detail: dict | None = None,
    actor_id: str | None = None,
    occurred_at: datetime | None = None,
) -> CaseEvent:
    event = CaseEvent(
        tenant_id=case.tenant_id,
        case_id=case.id,
        type=type,
        source=source,
        summary=summary[:500],
        detail=detail or {},
        actor_id=actor_id,
        occurred_at=occurred_at or utcnow(),
    )
    db.add(event)
    db.flush()
    return event


def list_events(db: Session, case: Case) -> list[CaseEvent]:
    return list(
        db.scalars(
            select(CaseEvent)
            .where(CaseEvent.tenant_id == case.tenant_id, CaseEvent.case_id == case.id)
            .order_by(CaseEvent.occurred_at.desc(), CaseEvent.created_at.desc())
        )
    )


# ---------------------------------------------------------------------------- requirements


def requirement_out(req: Requirement, now: datetime | None = None) -> RequirementOut:
    now = now or utcnow()
    end = req.received_at or now
    return RequirementOut(
        id=req.id,
        code=req.code,
        description=req.description,
        status=req.status,
        source=req.source,
        opened_at=req.opened_at,
        sla_days=req.sla_days,
        due_at=req.due_at,
        received_at=req.received_at,
        overdue=req.status == RequirementStatus.OPEN.value and now > req.due_at,
        days_open=max(0, (end - req.opened_at).days),
    )


def open_requirement(
    db: Session,
    case: Case,
    *,
    code: str,
    description: str,
    sla_days: int = 10,
    source: str,
    actor_id: str | None = None,
    opened_at: datetime | None = None,
) -> Requirement:
    """Open a requirement. Service-level due date uses calendar days (business calendars not modeled)."""
    opened_at = opened_at or utcnow()
    req = Requirement(
        tenant_id=case.tenant_id,
        case_id=case.id,
        code=code,
        description=description,
        sla_days=sla_days,
        source=source,
        opened_at=opened_at,
        due_at=opened_at + timedelta(days=sla_days),
    )
    db.add(req)
    db.flush()
    add_event(db, case, "requirement.opened", source, f"Requirement opened: {description}",
              detail={"code": code, "requirement_id": req.id, "sla_days": sla_days},
              actor_id=actor_id, occurred_at=opened_at)
    audit.record(
        db, tenant_id=case.tenant_id, action="requirement.opened", entity_type="requirement", entity_id=req.id,
        payload={"case_id": case.id, "code": code, "sla_days": sla_days, "source": source},
        actor_id=actor_id, actor_kind="user" if source == "user" else source,
    )
    return req


def set_requirement_status(
    db: Session,
    case: Case,
    req: Requirement,
    status: RequirementStatus,
    *,
    source: str,
    actor_id: str | None = None,
    at: datetime | None = None,
) -> Requirement:
    if req.status == status.value:
        return req
    previous = req.status
    req.status = status.value
    req.received_at = (at or utcnow()) if status == RequirementStatus.RECEIVED else None
    add_event(db, case, "requirement.status_changed", source, f"Requirement {req.code}: {previous} → {status.value}",
              detail={"code": req.code, "requirement_id": req.id}, actor_id=actor_id, occurred_at=at)
    audit.record(
        db, tenant_id=case.tenant_id, action="requirement.status_changed", entity_type="requirement",
        entity_id=req.id, payload={"case_id": case.id, "from": previous, "to": status.value, "source": source},
        actor_id=actor_id, actor_kind="user" if source == "user" else source,
    )
    return req


def find_open_requirement(db: Session, case: Case, code: str) -> Requirement | None:
    return db.scalar(
        select(Requirement)
        .where(
            Requirement.tenant_id == case.tenant_id,
            Requirement.case_id == case.id,
            Requirement.code == code,
            Requirement.status == RequirementStatus.OPEN.value,
        )
        .order_by(Requirement.opened_at)
        .limit(1)
    )


def get_requirement(db: Session, case: Case, req_id: str) -> Requirement:
    req = get_scoped(db, Requirement, req_id, case.tenant_id)
    if req.case_id != case.id:
        raise NotFoundError("Requirement not found")
    return req


def list_requirements(db: Session, case: Case) -> list[Requirement]:
    return list(
        db.scalars(
            select(Requirement)
            .where(Requirement.tenant_id == case.tenant_id, Requirement.case_id == case.id)
            .order_by(Requirement.opened_at)
        )
    )


# ---------------------------------------------------------------------------- tasks


def create_task(db: Session, principal: Principal, case: Case, data: TaskCreate) -> Task:
    if not principal.has(Perm.TASK_MANAGE):
        raise PermissionDenied("not allowed to manage tasks")
    task = Task(
        tenant_id=case.tenant_id,
        case_id=case.id,
        title=data.title,
        detail=data.detail,
        owner_role=data.owner_role,
        assignee_user_id=data.assignee_user_id,
        dedupe_key=f"manual:{secrets.token_hex(8)}",
        created_by=principal.user_id,
    )
    db.add(task)
    db.flush()
    add_event(db, case, "task.created", "user", f"Task created: {data.title}", detail={"task_id": task.id},
              actor_id=principal.user_id)
    audit.record_by(db, principal, "task.created", "task", task.id, {"case_id": case.id, "source": "user"})
    return task


def finding_dedupe_key(rule_code: str, field: str) -> str:
    return f"finding:{rule_code}:{field}"


def create_tasks_from_findings(
    db: Session, principal: Principal, case: Case, findings: list[FindingRef]
) -> tuple[list[Task], list[str]]:
    """One open task per (rule_code, field). Re-running never duplicates an open task."""
    if not principal.has(Perm.TASK_MANAGE):
        raise PermissionDenied("not allowed to manage tasks")
    open_keys = set(
        db.scalars(
            select(Task.dedupe_key).where(
                Task.tenant_id == case.tenant_id, Task.case_id == case.id, Task.status == TaskStatus.OPEN.value
            )
        )
    )
    created: list[Task] = []
    skipped: list[str] = []
    for f in findings:
        if f.severity not in ("blocker", "warning"):
            continue
        key = finding_dedupe_key(f.rule_code, f.field)
        if key in open_keys:
            skipped.append(f.rule_code)
            continue
        open_keys.add(key)
        task = Task(
            tenant_id=case.tenant_id,
            case_id=case.id,
            title=f"[{f.rule_code}] {f.message}"[:300],
            detail=f.fix,
            source="finding",
            rule_code=f.rule_code,
            rule_version=f.rule_version,
            field=f.field,
            severity=f.severity,
            owner_role=f.owner,
            assignee_user_id=case.advisor_user_id if f.owner == Role.ADVISOR.value else None,
            dedupe_key=key,
            created_by=principal.user_id,
        )
        db.add(task)
        created.append(task)
    db.flush()
    if created:
        codes = [t.rule_code for t in created]
        add_event(db, case, "tasks.created_from_findings", "user", f"{len(created)} fix task(s) created",
                  detail={"rule_codes": codes}, actor_id=principal.user_id)
        audit.record_by(db, principal, "tasks.created_from_findings", "case", case.id,
                        {"rule_codes": codes, "skipped_existing": skipped})
    return created, skipped


def get_task(db: Session, case: Case, task_id: str) -> Task:
    task = get_scoped(db, Task, task_id, case.tenant_id)
    if task.case_id != case.id:
        raise NotFoundError("Task not found")
    return task


def update_task(db: Session, principal: Principal, case: Case, task_id: str, data: TaskUpdate) -> Task:
    if not principal.has(Perm.TASK_MANAGE):
        raise PermissionDenied("not allowed to manage tasks")
    task = get_task(db, case, task_id)
    changes: dict = {}
    if data.assignee_user_id is not None and data.assignee_user_id != task.assignee_user_id:
        identity.get_user(db, case.tenant_id, data.assignee_user_id)  # must exist in tenant
        changes["assignee_user_id"] = data.assignee_user_id
        task.assignee_user_id = data.assignee_user_id
    if data.status is not None and data.status.value != task.status:
        if task.status != TaskStatus.OPEN.value:
            # Reopening could collide with a newer open task for the same finding.
            raise ConflictError("closed tasks cannot be reopened; create a new task")
        changes["status"] = {"from": task.status, "to": data.status.value}
        task.status = data.status.value
        task.completed_at = utcnow()
    if changes:
        add_event(db, case, "task.updated", "user", f"Task updated: {task.title}"[:500],
                  detail={"task_id": task.id, **changes}, actor_id=principal.user_id)
        audit.record_by(db, principal, "task.updated", "task", task.id, {"case_id": case.id, **changes})
    return task


def list_tasks(db: Session, case: Case, status: str | None = None) -> list[Task]:
    q = select(Task).where(Task.tenant_id == case.tenant_id, Task.case_id == case.id)
    if status:
        q = q.where(Task.status == status)
    return list(db.scalars(q.order_by(Task.created_at)))
