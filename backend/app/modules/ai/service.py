"""AI jobs: build a minimal masked input, run the gateway asynchronously, record human dispositions.

AI only explains, drafts or flags. Nothing here writes to cases, rule runs or reviews; outputs are
stored on the job and need a person to accept them or dismiss them with a reason.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_scoped, utcnow
from app.core.errors import ConflictError, PermissionDenied, ValidationFailed
from app.modules.ai import gateway
from app.modules.ai.masking import mask, party_names
from app.modules.ai.models import AIJob
from app.modules.ai.prompts import TASKS
from app.modules.ai.providers import Provider
from app.modules.audit import service as audit
from app.modules.cases import service as cases
from app.modules.cases.models import Case, product_line
from app.modules.identity.permissions import Perm, Principal
from app.modules.review import service as review
from app.modules.review.checks import run_checks
from app.modules.rules import service as rules

SUBJECT_FOR_TASK = {"nigo_explain": "rule_run", "agent_message": "rule_run", "bi_quality_review": "bi_review"}
MIN_DISMISS_REASON = 5
_ALL_CHECK_CODES = {r["code"] for r in run_checks({"replacement": {"is_replacement": True}})}


# ---------------------------------------------------------------------------- inputs


def build_input(db: Session, job: AIJob) -> tuple[dict, set[str], list[str]]:
    """Return (masked payload, codes the answer may mention, list of field paths sent)."""
    case = cases.get_case(db, job.tenant_id, job.case_id)
    names = party_names(case.app_data or {})
    if job.subject_type == "rule_run":
        run = rules.get_run(db, case, job.subject_id)
        payload = {
            "case_number": case.case_number,
            "product_type": case.product_type,
            "product_line": product_line(case.product_type),
            "score": run.score,
            "findings": [
                {k: f[k] for k in ("rule_code", "rule_version", "severity", "field", "message", "fix", "owner")}
                for f in run.findings
            ],
        }
        fields = ["case_number", "product_type", "product_line", "score",
                  "findings[rule_code,rule_version,severity,field,message,fix,owner]"]
        allowed = rules.all_rule_codes(db, case.tenant_id)
    else:
        bi = review.get_review(db, job.tenant_id, job.subject_id)
        payload = {"case_number": case.case_number, **review.ai_input(bi)}
        fields = ["case_number", *(f"{k}[{','.join(v)}]" if isinstance(v, dict) else k
                                   for k, v in payload.items() if k != "case_number")]
        allowed = _ALL_CHECK_CODES | rules.all_rule_codes(db, case.tenant_id)
    return mask(payload, names), allowed, fields


# ---------------------------------------------------------------------------- jobs


def create_job(db: Session, principal: Principal, task: str, subject_id: str | None, case_id: str) -> AIJob:
    if not principal.has(Perm.AI_REQUEST):
        raise PermissionDenied("not allowed to request AI assistance")
    if task not in TASKS:
        raise ValidationFailed(f"unknown task {task!r}; expected one of {list(TASKS)}")
    case = cases.get_case_for(db, principal, case_id)
    subject_type = SUBJECT_FOR_TASK[task]
    if subject_type == "rule_run":
        run = rules.get_run(db, case, subject_id) if subject_id else rules.latest_run(db, case)
        if run is None:
            raise ConflictError("run a readiness check first")
        subject_id = run.id
    else:
        bi = review.get_review(db, principal.tenant_id, subject_id) if subject_id else \
            review.latest_review_for_case(db, case)
        if bi is None or bi.case_id != case.id:
            raise ConflictError("this case has no best-interest review")
        subject_id = bi.id
    job = AIJob(tenant_id=case.tenant_id, task=task, subject_type=subject_type, subject_id=subject_id,
                case_id=case.id, requested_by=principal.user_id)
    db.add(job)
    db.flush()
    audit.record_by(db, principal, "ai.job.requested", "ai_job", job.id,
                    {"task": task, "subject_type": subject_type, "subject_id": subject_id, "case_id": case.id})
    return job


def execute_job(db: Session, job_id: str, tenant_id: str, provider: Provider) -> AIJob:
    job = get_scoped(db, AIJob, job_id, tenant_id)
    if job.status != "queued":
        return job
    job.status, job.started_at = "running", utcnow()
    db.commit()
    try:
        payload, allowed, fields = build_input(db, job)
        result = gateway.run(job.task, payload, allowed, provider)
    except Exception as exc:  # noqa: BLE001 - a job must always end in a terminal state
        db.rollback()
        job = get_scoped(db, AIJob, job_id, tenant_id)
        job.status, job.finished_at, job.errors = "failed", utcnow(), [f"{type(exc).__name__}: {exc}"]
        audit.record(db, tenant_id=tenant_id, action="ai.job.failed", entity_type="ai_job", entity_id=job.id,
                     payload={"task": job.task, "error": type(exc).__name__}, actor_kind="system")
        db.commit()
        return job

    job.status = result.status
    job.provider, job.model, job.template_version = result.provider, result.model, result.template_version
    job.attempts, job.latency_ms, job.prompt_sha256 = result.attempts, result.latency_ms, result.prompt_sha256
    job.input_fields, job.result, job.errors = fields, result.output, result.errors
    job.finished_at = utcnow()
    case = cases.get_case(db, tenant_id, job.case_id)
    label = "AI output ready" if result.status == "succeeded" else "Rule-based fallback ready (AI unavailable)"
    cases.add_event(db, case, "ai.output", "ai", f"{label}: {job.task}",
                    detail={"job_id": job.id, "status": job.status, "model": job.model})
    audit.record(
        db, tenant_id=tenant_id, action="ai.output.generated", entity_type="ai_job", entity_id=job.id,
        payload={
            "task": job.task, "status": job.status, "provider": job.provider, "model": job.model,
            "template_version": job.template_version, "attempts": job.attempts, "latency_ms": job.latency_ms,
            "prompt_sha256": job.prompt_sha256, "input_fields": fields, "subject_id": job.subject_id,
            "errors": result.errors,
        },
        actor_kind="system",
    )
    db.commit()
    return job


def get_job_for(db: Session, principal: Principal, job_id: str) -> AIJob:
    job = get_scoped(db, AIJob, job_id, principal.tenant_id)
    cases.get_case_for(db, principal, job.case_id)  # advisor scoping
    return job


def dispose(db: Session, principal: Principal, job: AIJob, accept: bool, reason: str | None) -> AIJob:
    if not principal.has(Perm.AI_DISPOSE):
        raise PermissionDenied("not allowed to accept or dismiss AI output")
    if job.status not in ("succeeded", "fallback"):
        raise ConflictError(f"job is {job.status}; there is no output to accept or dismiss")
    if job.disposition:
        raise ConflictError(f"output was already {job.disposition}")
    reason = (reason or "").strip() or None
    if not accept and (not reason or len(reason) < MIN_DISMISS_REASON):
        raise ValidationFailed(f"a reason of at least {MIN_DISMISS_REASON} characters is required to dismiss")
    job.disposition = "accepted" if accept else "dismissed"
    job.disposition_reason, job.disposed_by, job.disposed_at = reason, principal.user_id, utcnow()
    case = cases.get_case(db, job.tenant_id, job.case_id)
    cases.add_event(db, case, f"ai.output.{job.disposition}", "user", f"AI output {job.disposition}: {job.task}",
                    detail={"job_id": job.id, "reason": reason}, actor_id=principal.user_id)
    audit.record_by(db, principal, f"ai.output.{job.disposition}", "ai_job", job.id,
                    {"task": job.task, "reason": reason, "status": job.status, "model": job.model})
    return job


def list_jobs(db: Session, principal: Principal, case_id: str) -> list[AIJob]:
    case = cases.get_case_for(db, principal, case_id)
    return list(db.scalars(select(AIJob).where(AIJob.tenant_id == case.tenant_id, AIJob.case_id == case.id)
                           .order_by(AIJob.created_at.desc())))


def outputs_for_subject(db: Session, tenant_id: str, subject_type: str, subject_id: str) -> list[dict]:
    jobs = db.scalars(select(AIJob).where(AIJob.tenant_id == tenant_id, AIJob.subject_type == subject_type,
                                          AIJob.subject_id == subject_id).order_by(AIJob.created_at))
    return [
        {
            "job_id": j.id, "task": j.task, "status": j.status, "provider": j.provider, "model": j.model,
            "template_version": j.template_version, "attempts": j.attempts, "created_at": j.created_at.isoformat(),
            "result": j.result, "generated_by": (j.result or {}).get("generated_by"),
            "disposition": j.disposition, "disposition_reason": j.disposition_reason,
        }
        for j in jobs
    ]


def case_for(db: Session, job: AIJob) -> Case:
    return cases.get_case(db, job.tenant_id, job.case_id)
