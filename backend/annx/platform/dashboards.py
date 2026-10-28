"""Dashboard figures for the unified Ebix LifeAnnx platform (plan U3, decisions D-1 and D-4). Read-only.

Every figure is computed with the visibility rules of its own business, reused unchanged: LifeAnnx's case list for
life (an advisor counts only their own cases) and Annx's search, review queue and reject list for annuity (by the
user's actions and business units). Nothing here gives a user sight of records they could not already open.

D-1: life figures count life cases only. LifeAnnx's annuity cases are reported separately as legacy, because annuity
order entry belongs to Annx.
"""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal
from annx.review import service as review
from annx.transactions import service as transactions
from annx.transactions.models import Transaction, TxStatus
from annx.transmission import service as transmission
from app.core.db import utcnow
from app.modules.cases import service as cases
from app.modules.cases.models import Case, product_line
from app.modules.identity.permissions import Perm, Principal

ALL_CASES = 10_000  # prototype volumes; a real deployment would count in SQL


def _life_and_legacy(db: Session, p: Principal) -> tuple[list[Case], list[Case]]:
    visible = cases.list_cases(db, p, limit=ALL_CASES)
    life = [c for c in visible if product_line(c.product_type) == "life"]
    legacy = [c for c in visible if product_line(c.product_type) == "annuity"]
    return life, legacy


def _life_counts(summaries: list[dict], legacy: list[Case]) -> dict:
    by_status: dict[str, int] = {}
    for s in summaries:
        by_status[s["status"]] = by_status.get(s["status"], 0) + 1
    return {
        "cases": len(summaries),
        "by_status": by_status,
        "open_requirements": sum(s["open_requirements"] for s in summaries),
        "overdue_requirements": sum(s["overdue_requirements"] for s in summaries),
        "cases_with_overdue": sum(1 for s in summaries if s["overdue_requirements"]),
        "open_tasks": sum(s["open_tasks"] for s in summaries),
        "legacy_annuity_cases": len(legacy),
    }


def life_dashboard(db: Session, p: Principal, now: datetime | None = None) -> dict:
    now = now or utcnow()
    life, legacy = _life_and_legacy(db, p)
    summaries = cases.summarize(db, p.tenant_id, life, now)
    keep = ("id", "case_number", "client_name", "product_name", "product_type", "carrier_name", "status",
            "advisor_name", "open_requirements", "overdue_requirements", "updated_at")
    brief = [{k: s[k] for k in keep} for s in summaries]
    return {
        "scope": "all" if p.has(Perm.CASE_READ_ALL) else "mine",
        "counts": _life_counts(summaries, legacy),
        "recent": brief[:5],  # newest first, as LifeAnnx lists them
        "attention": sorted((s for s in brief if s["overdue_requirements"]),
                            key=lambda s: -s["overdue_requirements"])[:10],
        "legacy_annuity": [{"id": c.id, "case_number": c.case_number, "product_type": c.product_type,
                            "product_name": c.product_name, "status": c.status} for c in legacy],
    }


def life_overview(db: Session, p: Principal) -> dict:
    if not p.has(Perm.CASE_READ):
        return {"available": False}
    life, legacy = _life_and_legacy(db, p)
    return {"available": True, **_life_counts(cases.summarize(db, p.tenant_id, life), legacy)}


def annuity_overview(db: Session, p: AnnxPrincipal) -> dict:
    """Headline counts in the user's Annx scope; unlike the Annx dashboard it creates no reminder notifications."""
    out: dict = {"available": True}
    if p.partner_type == "distributor" and (p.can("status_of_business.view") or p.can("transaction.create")):
        scoped = transactions.search(db, p, statuses=[s.value for s in TxStatus if s != TxStatus.DELETED],
                                     limit=ALL_CASES)
        by_status: dict[str, int] = {}
        for t in scoped:
            by_status[t.status] = by_status.get(t.status, 0) + 1
        out["transactions"] = len(scoped)
        out["by_status"] = by_status
    if p.can("review.queue"):
        out["review_queue"] = len(review.queue(db, p))
    out["recent_rejects"] = len(transmission.recent_rejects(db, p, limit=ALL_CASES))
    if p.can("platform.operate"):
        out["awaiting_transmission"] = db.scalar(
            select(func.count()).select_from(Transaction).where(Transaction.status == TxStatus.SUBMITTED)) or 0
    return out
