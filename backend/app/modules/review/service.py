"""Best-interest review service: capture, completeness checks, reviewer decisions, evidence pack.

LifeAnnx never decides whether a product is suitable. Checks report documentation gaps; the
reviewer approves, returns or closes. Approving with open blockers needs a recorded override reason.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_scoped, utcnow
from app.core.errors import ConflictError, PermissionDenied, ValidationFailed
from app.modules.audit import service as audit
from app.modules.cases import service as cases
from app.modules.cases.models import Case, product_line
from app.modules.identity import service as identity
from app.modules.identity.permissions import Perm, Principal
from app.modules.review.checks import CHECKS_VERSION, run_checks
from app.modules.review.models import EDITABLE, OPEN, BestInterestReview, ReviewStatus
from app.modules.review.schemas import ReviewUpdate

MIN_REASON = 10
SECTIONS = ("consumer_profile", "recommendation", "rationale", "alternatives", "disclosures", "replacement")


def _prefill(case: Case) -> dict:
    data = case.app_data or {}
    replacement = data.get("replacement") or {}
    return {
        "recommendation": {
            "product_type": case.product_type,
            "product_name": case.product_name,
            "carrier_name": case.carrier_name,
            "premium": (data.get("application") or {}).get("premium"),
            "surrender_period_years": (data.get("product") or {}).get("surrender_period_years"),
            "riders": [],
        },
        "rationale": (data.get("best_interest") or {}).get("rationale", ""),
        "replacement": {
            "is_replacement": bool(replacement.get("is_replacement")),
            "type": replacement.get("type"),
            "comparison_completed": False,
            "existing_surrender_charge": replacement.get("existing_surrender_charge_pct"),
        },
    }


def open_review_for_case(db: Session, case: Case) -> BestInterestReview | None:
    return db.scalar(
        select(BestInterestReview)
        .where(
            BestInterestReview.tenant_id == case.tenant_id,
            BestInterestReview.case_id == case.id,
            BestInterestReview.status.in_([s.value for s in OPEN]),
        )
        .order_by(BestInterestReview.created_at.desc())
        .limit(1)
    )


def latest_review_for_case(db: Session, case: Case) -> BestInterestReview | None:
    return db.scalar(
        select(BestInterestReview)
        .where(BestInterestReview.tenant_id == case.tenant_id, BestInterestReview.case_id == case.id)
        .order_by(BestInterestReview.created_at.desc())
        .limit(1)
    )


def create_review(db: Session, principal: Principal, case: Case) -> BestInterestReview:
    if not principal.has(Perm.REVIEW_EDIT):
        raise PermissionDenied("not allowed to start a best-interest review")
    if product_line(case.product_type) != "annuity":
        raise ValidationFailed("best-interest reviews apply to annuity cases only")
    if open_review_for_case(db, case):
        raise ConflictError("this case already has an open best-interest review")
    review = BestInterestReview(tenant_id=case.tenant_id, case_id=case.id, created_by=principal.user_id,
                                **_prefill(case))
    db.add(review)
    db.flush()
    _log(db, principal, case, review, "bi_review.created", "Best-interest review started")
    return review


def get_review_for(db: Session, principal: Principal, review_id: str) -> tuple[BestInterestReview, Case]:
    review = get_scoped(db, BestInterestReview, review_id, principal.tenant_id)
    case = cases.get_case_for(db, principal, review.case_id)  # applies advisor scoping
    return review, case


def get_review(db: Session, tenant_id: str, review_id: str) -> BestInterestReview:
    return get_scoped(db, BestInterestReview, review_id, tenant_id)


def update_review(db: Session, principal: Principal, case: Case, review: BestInterestReview,
                  data: ReviewUpdate) -> BestInterestReview:
    if not principal.has(Perm.REVIEW_EDIT):
        raise PermissionDenied("not allowed to edit best-interest reviews")
    if ReviewStatus(review.status) not in EDITABLE:
        raise ConflictError(f"review is {review.status}; only draft or returned reviews can be edited")
    changed = []
    for section in SECTIONS:
        value = getattr(data, section)
        if value is None:
            continue
        if isinstance(value, list):
            value = [v.model_dump() for v in value]
        elif hasattr(value, "model_dump"):
            value = value.model_dump()
        if getattr(review, section) != value:
            setattr(review, section, value)
            changed.append(section)
    if changed:
        review.data_version += 1
        _log(db, principal, case, review, "bi_review.updated", f"Best-interest review updated: {', '.join(changed)}",
             {"sections": changed, "data_version": review.data_version})
    return review


def check(db: Session, review: BestInterestReview) -> dict:
    results = run_checks(_review_doc(review))
    run = {
        "checks_version": CHECKS_VERSION,
        "data_version": review.data_version,
        "checked_at": utcnow().isoformat(),
        "results": results,
        "open_blockers": [r["code"] for r in results if r["severity"] == "blocker" and not r["passed"]],
        "open_warnings": [r["code"] for r in results if r["severity"] == "warning" and not r["passed"]],
    }
    review.check_results = run
    return run


def check_for(db: Session, principal: Principal, case: Case, review: BestInterestReview) -> dict:
    run = check(db, review)
    _log(db, principal, case, review, "bi_review.checked",
         f"Best-interest checks: {len(run['open_blockers'])} blocker(s), {len(run['open_warnings'])} warning(s)",
         {"checks_version": CHECKS_VERSION, "data_version": review.data_version,
          "open_blockers": run["open_blockers"], "open_warnings": run["open_warnings"]},
         source="rules")
    return run


def _current_checks(db: Session, principal: Principal, case: Case, review: BestInterestReview) -> dict:
    run = review.check_results or {}
    if run.get("data_version") != review.data_version or run.get("checks_version") != CHECKS_VERSION:
        run = check_for(db, principal, case, review)
    return run


def submit_review(db: Session, principal: Principal, case: Case, review: BestInterestReview) -> dict:
    if not principal.has(Perm.REVIEW_EDIT):
        raise PermissionDenied("not allowed to submit best-interest reviews")
    if ReviewStatus(review.status) not in EDITABLE:
        raise ConflictError(f"review is {review.status} and cannot be submitted")
    run = _current_checks(db, principal, case, review)
    review.status = ReviewStatus.SUBMITTED.value
    review.submitted_by, review.submitted_at = principal.user_id, utcnow()
    _log(db, principal, case, review, "bi_review.submitted", "Best-interest review submitted to reviewer",
         {"open_blockers": run["open_blockers"]})
    return run


def decide(db: Session, principal: Principal, case: Case, review: BestInterestReview, action: str,
           reason: str | None, override_reason: str | None) -> BestInterestReview:
    """Reviewer decision. Approving with open blockers requires an override reason."""
    if not principal.has(Perm.REVIEW_DECIDE):
        raise PermissionDenied("only reviewers can decide best-interest reviews")
    if review.status != ReviewStatus.SUBMITTED.value:
        raise ConflictError(f"review is {review.status}; only submitted reviews can be decided")
    if review.submitted_by == principal.user_id:
        raise PermissionDenied("the submitter cannot decide their own review")
    reason = (reason or "").strip() or None
    override = (override_reason or "").strip() or None
    run = _current_checks(db, principal, case, review)
    blockers = run["open_blockers"]

    if action == "approve":
        if blockers and not override:
            raise ConflictError(
                f"{len(blockers)} open blocker(s): approving requires an override reason",
                {"open_blockers": blockers},
            )
        if blockers and len(override) < MIN_REASON:
            raise ValidationFailed(f"override reason must be at least {MIN_REASON} characters")
        new_status = ReviewStatus.APPROVED
        override = override if blockers else None
    else:
        if not reason or len(reason) < MIN_REASON:
            raise ValidationFailed(f"a reason of at least {MIN_REASON} characters is required to {action}")
        new_status = ReviewStatus.RETURNED if action == "return" else ReviewStatus.CLOSED
        override = None

    review.status = new_status.value
    review.decided_by, review.decided_at = principal.user_id, utcnow()
    review.decision_reason, review.override_reason = reason, override
    action_name = "bi_review.approved_with_override" if override else f"bi_review.{new_status.value}"
    _log(db, principal, case, review, action_name, f"Best-interest review {new_status.value} by reviewer",
         {"open_blockers": blockers, "reason": reason, "override_reason": override,
          "checks_version": run["checks_version"], "data_version": review.data_version})
    return review


def review_queue(db: Session, principal: Principal, status: str | None = None) -> list[dict]:
    q = select(BestInterestReview).where(BestInterestReview.tenant_id == principal.tenant_id)
    if status:
        q = q.where(BestInterestReview.status == status)
    items = []
    for review in db.scalars(q.order_by(BestInterestReview.updated_at.desc())):
        case = cases.get_case(db, principal.tenant_id, review.case_id)
        if not principal.has(Perm.CASE_READ_ALL) and case.advisor_user_id != principal.user_id:
            continue
        items.append((review, case))
    names = identity.user_names(db, principal.tenant_id, {c.advisor_user_id for _, c in items})
    return [
        {
            "id": r.id, "case_id": c.id, "case_number": c.case_number, "advisor_name": names.get(c.advisor_user_id, ""),
            "product_name": c.product_name, "status": r.status, "submitted_at": r.submitted_at,
            "open_blockers": len((r.check_results or {}).get("open_blockers", [])),
        }
        for r, c in items
    ]


def ai_input(review: BestInterestReview) -> dict:
    """The only review fields the AI quality review may see (no names, DOB, SSN, accounts or notes)."""
    profile = review.consumer_profile or {}
    return {
        "consumer_profile": {k: profile.get(k) for k in (
            "age", "investment_objective", "risk_tolerance", "time_horizon_years", "liquidity_needs",
            "liquid_net_worth", "net_worth", "annual_income", "tax_status", "financial_experience",
        )},
        "recommendation": {k: (review.recommendation or {}).get(k) for k in (
            "product_type", "premium", "surrender_period_years", "riders", "annual_fees_pct",
        )},
        "rationale": review.rationale,
        "alternatives": review.alternatives,
        "disclosures": review.disclosures,
        "replacement": {k: (review.replacement or {}).get(k) for k in (
            "is_replacement", "type", "comparison_completed", "existing_surrender_charge", "benefits_lost",
        )},
        # Recomputed (deterministic) so the AI always sees checks for the current documentation.
        "check_results": [
            {k: r[k] for k in ("code", "severity", "passed", "message")} for r in run_checks(_review_doc(review))
        ],
    }


def _review_doc(review: BestInterestReview) -> dict:
    return {s: getattr(review, s) for s in SECTIONS}


def _log(db: Session, principal: Principal, case: Case, review: BestInterestReview, action: str, summary: str,
         payload: dict | None = None, source: str = "user") -> None:
    cases.add_event(db, case, action, source, summary, detail={"review_id": review.id, **(payload or {})},
                    actor_id=principal.user_id)
    audit.record_by(db, principal, action, "bi_review", review.id, {"case_id": case.id, **(payload or {})})


# ---------------------------------------------------------------------------- evidence pack

AI_LABEL = ("AI-generated draft. Assistive only; it is not a suitability determination and was not used to "
            "make any decision. Shown with the human disposition recorded for it.")


def evidence_pack(db: Session, case: Case, review: BestInterestReview, ai_outputs: list[dict]) -> dict:
    names = identity.user_names(
        db, case.tenant_id,
        {u for u in (case.advisor_user_id, review.submitted_by, review.decided_by, review.created_by) if u},
    )
    history = [
        {"seq": e.seq, "at": e.created_at.isoformat(), "action": e.action,
         "actor": names.get(e.actor_id or "", e.actor_id), "hash": e.hash}
        for e in sorted(audit.list_events(db, case.tenant_id, entity_id=review.id, limit=1000), key=lambda e: e.seq)
    ]
    return {
        "generated_at": utcnow().isoformat(),
        "case": {
            "case_number": case.case_number, "product_type": case.product_type, "product_name": case.product_name,
            "carrier_name": case.carrier_name, "advisor": names.get(case.advisor_user_id, ""),
            "client_name": cases.client_name(case),
        },
        "review": {
            "id": review.id, "status": review.status, "data_version": review.data_version,
            "submitted_by": names.get(review.submitted_by or "", None), "submitted_at": _iso(review.submitted_at),
            "decided_by": names.get(review.decided_by or "", None), "decided_at": _iso(review.decided_at),
            "decision_reason": review.decision_reason, "override_reason": review.override_reason,
        },
        "documentation": _review_doc(review),
        "completeness_checks": review.check_results,
        "ai_outputs": [{**o, "label": AI_LABEL, "ai_generated": True} for o in ai_outputs],
        "history": history,
        "statement": "LifeAnnx records documentation and the reviewer's decision. It does not determine suitability; "
                     "the carrier remains system of record.",
    }


def _iso(value) -> str | None:  # noqa: ANN001
    return value.isoformat() if value else None
