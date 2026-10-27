"""AI assistance for transactions (SPEC FR-20, US-06, US-09, §11; LA-AI-01, -02, -06…12; BR-AI-01…09).

- NIGO explanation (US-06): for the latest validation results, one plain-language fix per result with its owner and
  a draft note to the client. It never changes the results (BR-AI-05).
- Suitability documentation review (US-09): for a case at the review stop, a quality rating, documentation gaps and
  reviewer questions from a fixed checklist; never a suitable/unsuitable verdict (BR-AI-09).

Only the fields each task needs are sent, then masked (LA-AI-08). The request returns at once with a Queued output;
the job fills it and the client polls it (LA-AI-07). A person accepts it, or dismisses it with a reason (LA-AI-06).
"""

import hashlib
import json
import re
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from annx.ai import gateway
from annx.ai.models import AIOutput
from annx.identity import AnnxPrincipal
from annx.suitability import service as suitability
from annx.transactions import service as transactions
from annx.transactions.models import Transaction, TxStatus
from annx.validation import engine as checks
from annx.validation import service as validation
from annx.validation.models import ValidationRun
from app.core.db import get_scoped, utcnow
from app.core.errors import ConflictError, PermissionDenied, ValidationFailed
from app.modules.ai.masking import mask
from app.modules.audit import service as audit
from app.modules.rules.engine import age_on


def _names(tx: Transaction) -> list[str]:
    """Every person's name on the case, so free text can be scrubbed of them."""
    d = tx.data or {}
    parties = d.get("parties") or {}
    people = [parties.get("owner") or {}, parties.get("joint_owner") or {}, parties.get("annuitant") or {}]
    names = [" ".join(x for x in (p.get("first_name"), p.get("last_name")) if x) for p in people]
    names += [b.get("name") or "" for b in parties.get("beneficiaries") or []]
    names += [p.get("name") or "" for p in (d.get("producers") or {}).get("producers") or []]
    return [n for n in names if n]


def _scrub(payload: dict, tx: Transaction) -> dict:
    """Masking (LA-AI-08): other insurers' names are replaced as whole phrases first — scrubbing their words one by
    one would also hide ordinary words such as "Annuity" — then people's names and identifiers are masked."""
    text = json.dumps(payload)
    for company in sorted({x.get("company") or "" for x in ((tx.data or {}).get("payments") or {}).get("exchanges")
                           or []} - {""}, key=len, reverse=True):
        text = re.sub(re.escape(json.dumps(company)[1:-1]), "[COMPANY]", text, flags=re.IGNORECASE)
    return mask(json.loads(text), _names(tx))


def _premium_band(premium: float | None) -> str:
    if not premium:
        return "not entered"
    for limit, label in ((100_000, "under $100k"), (500_000, "$100k–$500k"), (1_000_000, "$500k–$1m")):
        if premium < limit:
            return label
    return "$1m or more"


# ---------------------------------------------------------------------------- inputs (minimized, then masked)


def nigo_input(db: Session, tx: Transaction) -> tuple[dict, set[str], str]:
    run = validation.latest_run(db, tx)
    if run is None or (not run.errors and not run.warnings):
        raise ConflictError("there is nothing to explain: validate the application first, and it must have "
                            "errors or warnings")
    results = [{"code": r["code"], "kind": kind, "source": r["source"], "field": r["field"],
                "section": r["section"], "message": r["message"]}
               for kind, rows in (("error", run.errors), ("warning", run.warnings)) for r in rows]
    payload = {"product_type": tx.product_type, "transaction_type": tx.transaction_type, "results": results}
    return _scrub(payload, tx), {r["code"] for r in results}, run.id


def documentation_checks(db: Session, tx: Transaction) -> list[dict]:
    """The fixed checklist the review is based on (deterministic; the AI only explains it)."""
    run = db.get(ValidationRun, tx.submitted_run_id) if tx.submitted_run_id else None
    warnings = run.warnings if run else []
    data = tx.data or {}
    answers = (data.get("questions") or {}).get("answers") or {}
    pay = data.get("payments") or {}
    owner_age = age_on(((data.get("parties") or {}).get("owner") or {}).get("dob"), utcnow().date().isoformat())
    attached = {a.requirement for a in validation.attachments(db, tx)}
    missing = [r.label for r in checks.requirements(data) if r.code not in attached]
    autofail = [w["message"] for w in warnings if w["code"].endswith("-AUTOFAIL")]
    flagged = [w["message"] for w in warnings if w["code"].endswith("-WARN")]
    replacement_ok = not pay.get("is_replacement") or (
        any(x.get("company") and x.get("policy_number") for x in pay.get("exchanges") or [])
        and "REPLACEMENT_FORM" in attached)
    senior_ok = owner_age is None or owner_age < 75 or answers.get("SENIOR_REVIEW") == "yes"

    def check(code: str, passed: bool, message: str, question: str) -> dict:
        return {"code": code, "passed": passed, "message": message, "question": question}

    return [
        check("DOC-AUTOFAIL", not autofail, "; ".join(autofail) or "No AutoFail answers.",
              "What did the rep discuss with the client about the answer that sent this case to review, and where "
              "is that recorded?"),
        check("DOC-WARNING-ANSWERS", not flagged, "; ".join(flagged) or "No Warning answers.",
              "How does the file explain the answers flagged for reviewer attention?"),
        check("DOC-ATTACHMENTS", not missing, ("Missing: " + ", ".join(missing)) if missing else "All attached.",
              "When will the missing supporting documents be added to the file?"),
        check("DOC-REPLACEMENT", replacement_ok,
              "Replacement documented with the policy details and the replacement form." if replacement_ok else
              "The replacement is not fully documented (policy details or replacement form missing).",
              "What comparison of the old and new contracts did the rep give the client?"),
        check("DOC-SENIOR", senior_ok,
              "Senior-client step documented or not needed." if senior_ok else
              "The owner is 75 or older and the trusted-contact step is not confirmed.",
              "Was the product explained with a trusted contact present, and where is that noted?"),
    ]


def review_input(db: Session, tx: Transaction) -> tuple[dict, set[str]]:
    run = db.get(ValidationRun, tx.submitted_run_id) if tx.submitted_run_id else None
    answers = ((tx.data or {}).get("questions") or {}).get("answers") or {}
    qa = []
    for q in suitability.questions(db, tx.tenant_id, include_retired=False):
        if q.code in answers:
            chosen = answers[q.code] if isinstance(answers[q.code], list) else [answers[q.code]]
            qa.append({"question": q.text, "answer": ", ".join(o["label"] for o in q.options if o["code"] in chosen)})
    owner = ((tx.data or {}).get("parties") or {}).get("owner") or {}
    payload = {"product_type": tx.product_type, "premium_band": _premium_band(tx.premium),
               "owner_age": age_on(owner.get("dob"), utcnow().date().isoformat()),
               "suitability_score": run.suitability_score if run else None,
               "review_reasons": run.review.get("reasons", []) if run else [],
               "answers": qa, "checks": documentation_checks(db, tx)}
    return _scrub(payload, tx), {c["code"] for c in payload["checks"]}


# ---------------------------------------------------------------------------- request, run, dispose


def request(db: Session, p: AnnxPrincipal, tx_id: str, task: str) -> tuple[AIOutput, dict, set[str]]:
    tx = transactions.get(db, p, tx_id)
    if not p.can("ai.request", tx.business_unit_id):
        raise PermissionDenied("you cannot request AI assistance in this business unit")
    run_id = None
    if task == "nigo_explanation":
        payload, allowed, run_id = nigo_input(db, tx)
    elif task == "documentation_review":
        if tx.status != TxStatus.UNDER_REVIEW:
            raise ConflictError("the documentation review is for a case waiting at the review stop")
        if not p.can("review.queue", tx.business_unit_id):
            raise PermissionDenied("the documentation review is requested by the reviewer")
        payload, allowed = review_input(db, tx)
    else:
        raise ValidationFailed(f"unknown AI task {task!r}")
    out = AIOutput(tenant_id=tx.tenant_id, transaction_id=tx.id, task=task, status="queued", requested_by=p.user_id,
                   validation_run_id=run_id,
                   input_sha256=hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest())
    db.add(out)
    db.flush()
    transactions._event(db, tx, "ai_requested", p.user_id, {"task": task, "output": out.id})
    audit.record(db, tenant_id=tx.tenant_id, action="annx.ai.requested", entity_type="ai_output", entity_id=out.id,
                 payload={"task": task, "transaction": tx.id, "input_sha256": out.input_sha256},
                 actor_id=p.user_id, actor_kind="user")
    return out, payload, allowed


def run_job(session_factory: Callable[[], Session], provider: gateway.Provider, output_id: str, payload: dict,
            allowed: set[str]) -> None:
    """The background job (LA-AI-07). Always ends Succeeded (AI) or Fallback (rule-based text)."""
    with session_factory() as db:
        out = db.get(AIOutput, output_id)
        if out is None or out.status != "queued":
            return
        try:
            result = gateway.run(out.task, payload, allowed, provider)
            out.status, out.output, out.generated_by, out.label = (result.status, result.output, result.generated_by,
                                                                   result.label)
            out.provider, out.model, out.prompt_version, out.prompt_sha256 = (result.provider, result.model or "",
                                                                              result.prompt_version,
                                                                              result.prompt_sha256)
            out.attempts, out.latency_ms, out.errors = result.attempts, result.latency_ms, result.errors
        except Exception as exc:  # noqa: BLE001 — the job must never leave an output queued forever
            out.status, out.errors = "failed", [f"job error: {type(exc).__name__}"]
        tx = db.get(Transaction, out.transaction_id)
        transactions._event(db, tx, "ai_output", None, {"task": out.task, "status": out.status,
                                                        "generated_by": out.generated_by, "output": out.id})
        audit.record(db, tenant_id=out.tenant_id, action="annx.ai.generated", entity_type="ai_output",
                     entity_id=out.id, payload={"task": out.task, "status": out.status, "provider": out.provider,
                                                "model": out.model, "prompt_version": out.prompt_version,
                                                "prompt_sha256": out.prompt_sha256, "attempts": out.attempts,
                                                "errors": out.errors}, actor_kind="system")
        db.commit()


def outputs(db: Session, tx: Transaction) -> list[AIOutput]:
    return list(db.scalars(select(AIOutput).where(AIOutput.tenant_id == tx.tenant_id,
                                                  AIOutput.transaction_id == tx.id)
                           .order_by(AIOutput.created_at.desc())))


def get(db: Session, p: AnnxPrincipal, output_id: str) -> AIOutput:
    out = get_scoped(db, AIOutput, output_id, p.tenant_id)
    transactions.get(db, p, out.transaction_id)  # scope
    return out


def dispose(db: Session, p: AnnxPrincipal, output_id: str, action: str, reason: str) -> AIOutput:
    """LA-AI-06: accept, or dismiss with a reason; logged. It changes nothing else (BR-AI-05)."""
    out = get(db, p, output_id)
    tx = db.get(Transaction, out.transaction_id)
    if not p.can("ai.dispose", tx.business_unit_id):
        raise PermissionDenied("you cannot accept or dismiss AI output in this business unit")
    if action not in ("accept", "dismiss"):
        raise ValidationFailed("the action is accept or dismiss")
    reason = (reason or "").strip()
    if action == "dismiss" and len(reason) < 3:
        raise ValidationFailed("say why you dismiss it")
    if out.status not in ("succeeded", "fallback"):
        raise ConflictError(f"a {out.status} output cannot be {action}ed yet")
    if out.disposition:
        raise ConflictError(f"this output was already {out.disposition}")
    out.disposition = "accepted" if action == "accept" else "dismissed"
    out.disposition_reason, out.disposed_by, out.disposed_at = reason[:1000], p.user_id, utcnow()
    db.flush()
    transactions._event(db, tx, f"ai_{out.disposition}", p.user_id, {"task": out.task, "reason": reason,
                                                                     "output": out.id})
    audit.record(db, tenant_id=tx.tenant_id, action=f"annx.ai.{out.disposition}", entity_type="ai_output",
                 entity_id=out.id, payload={"task": out.task, "reason": reason}, actor_id=p.user_id,
                 actor_kind="user")
    return out
