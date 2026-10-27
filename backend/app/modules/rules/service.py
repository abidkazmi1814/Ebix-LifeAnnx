"""Rules service: rule-set versioning, four-eyes activation and readiness checks.

Pass/fail, scores and routing come only from here. AI output never feeds back into these results.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_scoped, utcnow
from app.core.errors import ConflictError, NotFoundError, PermissionDenied
from app.modules.audit import service as audit
from app.modules.cases import service as cases
from app.modules.cases.models import Case, product_line
from app.modules.identity.permissions import Perm, Principal
from app.modules.rules import engine
from app.modules.rules.models import Rule, RuleRun, RuleSet, RuleSetStatus
from app.modules.rules.schemas import RuleSetCreate

# ---------------------------------------------------------------------------- rule sets


def create_rule_set(db: Session, principal: Principal, data: RuleSetCreate) -> RuleSet:
    if not principal.has(Perm.RULESET_MANAGE):
        raise PermissionDenied("only admins can create rule sets")
    latest = db.scalar(
        select(func.max(RuleSet.version)).where(RuleSet.tenant_id == principal.tenant_id, RuleSet.name == data.name)
    )
    rs = RuleSet(
        tenant_id=principal.tenant_id,
        name=data.name,
        version=(latest or 0) + 1,
        description=data.description,
        created_by=principal.user_id,
    )
    db.add(rs)
    db.flush()
    for r in data.rules:
        db.add(Rule(tenant_id=principal.tenant_id, rule_set_id=rs.id, **r.model_dump()))
    db.flush()
    audit.record_by(db, principal, "ruleset.created", "rule_set", rs.id,
                    {"name": rs.name, "version": rs.version, "rule_codes": [r.code for r in data.rules]})
    return rs


def activate_rule_set(db: Session, principal: Principal, rule_set_id: str) -> RuleSet:
    """Four-eyes: the activating admin must differ from the creator."""
    if not principal.has(Perm.RULESET_MANAGE):
        raise PermissionDenied("only admins can activate rule sets")
    rs = get_scoped(db, RuleSet, rule_set_id, principal.tenant_id)
    if rs.status != RuleSetStatus.DRAFT.value:
        raise ConflictError(f"rule set is {rs.status}; only drafts can be activated")
    if rs.created_by == principal.user_id:
        raise PermissionDenied("four-eyes rule: a different admin must activate this rule set")
    retired = []
    for prev in db.scalars(
        select(RuleSet).where(
            RuleSet.tenant_id == rs.tenant_id, RuleSet.name == rs.name, RuleSet.status == RuleSetStatus.ACTIVE.value
        )
    ):
        prev.status, prev.retired_at = RuleSetStatus.RETIRED.value, utcnow()
        retired.append(prev.version)
    rs.status, rs.activated_by, rs.activated_at = RuleSetStatus.ACTIVE.value, principal.user_id, utcnow()
    audit.record_by(db, principal, "ruleset.activated", "rule_set", rs.id,
                    {"name": rs.name, "version": rs.version, "created_by": rs.created_by, "retired_versions": retired})
    return rs


def list_rule_sets(db: Session, tenant_id: str) -> list[tuple[RuleSet, int]]:
    counts = dict(
        db.execute(
            select(Rule.rule_set_id, func.count()).where(Rule.tenant_id == tenant_id).group_by(Rule.rule_set_id)
        ).all()
    )
    sets = db.scalars(
        select(RuleSet).where(RuleSet.tenant_id == tenant_id).order_by(RuleSet.name, RuleSet.version.desc())
    )
    return [(rs, counts.get(rs.id, 0)) for rs in sets]


def get_rule_set(db: Session, tenant_id: str, rule_set_id: str) -> tuple[RuleSet, list[Rule]]:
    rs = get_scoped(db, RuleSet, rule_set_id, tenant_id)
    rules = list(db.scalars(select(Rule).where(Rule.tenant_id == tenant_id, Rule.rule_set_id == rs.id)
                            .order_by(Rule.code)))
    return rs, rules


def active_rule_sets(db: Session, tenant_id: str) -> list[RuleSet]:
    return list(
        db.scalars(
            select(RuleSet)
            .where(RuleSet.tenant_id == tenant_id, RuleSet.status == RuleSetStatus.ACTIVE.value)
            .order_by(RuleSet.name)
        )
    )


def _specs(db: Session, tenant_id: str, sets: list[RuleSet]) -> list[engine.RuleSpec]:
    by_id = {rs.id: rs for rs in sets}
    if not by_id:
        return []
    rules = db.scalars(select(Rule).where(Rule.tenant_id == tenant_id, Rule.rule_set_id.in_(by_id)))
    return [
        engine.RuleSpec(
            code=r.code, severity=r.severity, field=r.field, applies_to=tuple(r.applies_to), when=r.when,
            logic=r.logic, message=r.message, fix=r.fix, owner=r.owner, rule_set_id=r.rule_set_id,
            rule_set_version=by_id[r.rule_set_id].version,
        )
        for r in rules
    ]


def all_rule_codes(db: Session, tenant_id: str) -> set[str]:
    """Every rule code that exists in the tenant (used by the AI validator to spot invented codes)."""
    return set(db.scalars(select(Rule.code).where(Rule.tenant_id == tenant_id)))


# ---------------------------------------------------------------------------- readiness


def facts_for(case: Case) -> dict:
    return engine.build_facts(
        case.app_data or {},
        product_type=case.product_type,
        product_line=product_line(case.product_type),
        carrier_name=case.carrier_name,
    )


def run_readiness(
    db: Session, case: Case, *, actor_id: str | None, trigger: str = "user", actor_kind: str = "user"
) -> RuleRun:
    sets = active_rule_sets(db, case.tenant_id)
    if not sets:
        raise ConflictError("no active rule set; an admin must activate one first")
    facts = facts_for(case)
    result = engine.evaluate_rules(_specs(db, case.tenant_id, sets), facts)
    run = RuleRun(
        tenant_id=case.tenant_id,
        case_id=case.id,
        data_version=case.data_version,
        engine_version=engine.ENGINE_VERSION,
        input_hash=engine.facts_hash(facts),
        rule_sets=[{"id": rs.id, "name": rs.name, "version": rs.version} for rs in sets],
        score=result.score,
        blockers=result.blockers,
        warnings=result.warnings,
        findings=[f.as_dict() for f in result.findings],
        passed=result.passed,
        not_applicable=result.not_applicable,
        trigger=trigger,
        created_by=actor_id,
        created_at=utcnow(),
    )
    db.add(run)
    db.flush()
    codes = [f.rule_code for f in result.findings]
    cases.add_event(
        db, case, "readiness.checked", "rules",
        f"Readiness check: score {result.score}, {result.blockers} blocker(s), {result.warnings} warning(s)",
        detail={"run_id": run.id, "score": result.score, "rule_codes": codes}, actor_id=actor_id,
    )
    audit.record(
        db, tenant_id=case.tenant_id, action="rules.run", entity_type="case", entity_id=case.id,
        payload={
            "run_id": run.id, "rule_sets": run.rule_sets, "engine_version": run.engine_version,
            "input_hash": run.input_hash, "data_version": run.data_version, "score": run.score,
            "findings": [{"code": f.rule_code, "version": f.rule_version, "severity": f.severity}
                         for f in result.findings],
            "trigger": trigger,
        },
        actor_id=actor_id, actor_kind=actor_kind,
    )
    return run


def run_readiness_for(db: Session, principal: Principal, case: Case) -> RuleRun:
    if not principal.has(Perm.RULES_RUN):
        raise PermissionDenied("not allowed to run readiness checks")
    return run_readiness(db, case, actor_id=principal.user_id)


def latest_run(db: Session, case: Case) -> RuleRun | None:
    return db.scalar(
        select(RuleRun)
        .where(RuleRun.tenant_id == case.tenant_id, RuleRun.case_id == case.id)
        .order_by(RuleRun.created_at.desc())
        .limit(1)
    )


def get_run(db: Session, case: Case, run_id: str) -> RuleRun:
    run = get_scoped(db, RuleRun, run_id, case.tenant_id)
    if run.case_id != case.id:
        raise NotFoundError("Readiness run not found")
    return run


def list_runs(db: Session, case: Case, limit: int = 20) -> list[RuleRun]:
    return list(
        db.scalars(
            select(RuleRun)
            .where(RuleRun.tenant_id == case.tenant_id, RuleRun.case_id == case.id)
            .order_by(RuleRun.created_at.desc())
            .limit(limit)
        )
    )


def is_current(db: Session, case: Case, run: RuleRun) -> bool:
    active = sorted(rs.id for rs in active_rule_sets(db, case.tenant_id))
    return run.data_version == case.data_version and sorted(r["id"] for r in run.rule_sets) == active


def current_readiness(db: Session, principal: Principal, case: Case) -> RuleRun:
    """Latest run if it still matches the case data and active rules; otherwise re-run now."""
    run = latest_run(db, case)
    if run is None or not is_current(db, case, run):
        run = run_readiness(db, case, actor_id=principal.user_id, trigger="submit")
    return run


def snapshot(run: RuleRun) -> cases.ReadinessSnapshot:
    return cases.ReadinessSnapshot(
        run_id=run.id,
        score=run.score,
        blocker_codes=[f["rule_code"] for f in run.findings if f["severity"] == "blocker"],
        data_version=run.data_version,
    )


def finding_refs(run: RuleRun) -> list[cases.FindingRef]:
    return [
        cases.FindingRef(
            rule_code=f["rule_code"], rule_version=f["rule_version"], severity=f["severity"], field=f["field"],
            message=f["message"], fix=f["fix"], owner=f["owner"],
        )
        for f in run.findings
    ]
