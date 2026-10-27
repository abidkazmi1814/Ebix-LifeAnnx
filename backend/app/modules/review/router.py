from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.core.errors import NotFoundError
from app.modules.cases import service as cases
from app.modules.identity.deps import require
from app.modules.identity.permissions import Perm, Principal
from app.modules.review import evidence_html, service
from app.modules.review.schemas import CheckRun, DecisionRequest, ReviewOut, ReviewQueueItem, ReviewUpdate

router = APIRouter(tags=["best-interest review"])

# AI outputs are attached to the evidence pack by a provider set in main.py, so this module does not
# import the AI module (which itself reads reviews through this module's service).
_ai_outputs_provider = None


def set_ai_outputs_provider(provider) -> None:  # noqa: ANN001
    global _ai_outputs_provider
    _ai_outputs_provider = provider


@router.post("/cases/{case_id}/bi-review", response_model=ReviewOut, status_code=201)
def start_review(
    case_id: str, principal: Principal = Depends(require(Perm.REVIEW_EDIT)), db: Session = Depends(get_db)
) -> object:
    case = cases.get_case_for(db, principal, case_id)
    review = service.create_review(db, principal, case)
    db.commit()
    return review


@router.get("/cases/{case_id}/bi-review", response_model=ReviewOut)
def case_review(
    case_id: str, principal: Principal = Depends(require(Perm.CASE_READ)), db: Session = Depends(get_db)
) -> object:
    case = cases.get_case_for(db, principal, case_id)
    review = service.latest_review_for_case(db, case)
    if review is None:
        raise NotFoundError("no best-interest review for this case")
    return review


@router.get("/bi-reviews", response_model=list[ReviewQueueItem])
def queue(
    status: str | None = None, principal: Principal = Depends(require(Perm.CASE_READ)), db: Session = Depends(get_db)
) -> list:
    return service.review_queue(db, principal, status)


@router.get("/bi-reviews/{review_id}", response_model=ReviewOut)
def get_review(
    review_id: str, principal: Principal = Depends(require(Perm.CASE_READ)), db: Session = Depends(get_db)
) -> object:
    review, _ = service.get_review_for(db, principal, review_id)
    return review


@router.put("/bi-reviews/{review_id}", response_model=ReviewOut)
def update_review(
    review_id: str,
    body: ReviewUpdate,
    principal: Principal = Depends(require(Perm.REVIEW_EDIT)),
    db: Session = Depends(get_db),
) -> object:
    review, case = service.get_review_for(db, principal, review_id)
    service.update_review(db, principal, case, review, body)
    db.commit()
    return review


@router.post("/bi-reviews/{review_id}/check", response_model=CheckRun)
def run_check(
    review_id: str, principal: Principal = Depends(require(Perm.CASE_READ)), db: Session = Depends(get_db)
) -> dict:
    review, case = service.get_review_for(db, principal, review_id)
    run = service.check_for(db, principal, case, review)
    db.commit()
    return run


@router.post("/bi-reviews/{review_id}/submit", response_model=ReviewOut)
def submit(
    review_id: str, principal: Principal = Depends(require(Perm.REVIEW_EDIT)), db: Session = Depends(get_db)
) -> object:
    review, case = service.get_review_for(db, principal, review_id)
    service.submit_review(db, principal, case, review)
    db.commit()
    return review


@router.post("/bi-reviews/{review_id}/decision", response_model=ReviewOut)
def decision(
    review_id: str,
    body: DecisionRequest,
    principal: Principal = Depends(require(Perm.REVIEW_DECIDE)),
    db: Session = Depends(get_db),
) -> object:
    review, case = service.get_review_for(db, principal, review_id)
    db.commit()  # persist a fresh check even if the decision is rejected
    service.decide(db, principal, case, review, body.action, body.reason, body.override_reason)
    db.commit()
    return review


@router.get("/bi-reviews/{review_id}/evidence-pack", response_model=None)
def evidence_pack(
    review_id: str,
    format: Literal["json", "html"] = "json",
    principal: Principal = Depends(require(Perm.CASE_READ)),
    db: Session = Depends(get_db),
) -> dict | HTMLResponse:
    review, case = service.get_review_for(db, principal, review_id)
    ai_outputs = _ai_outputs_provider(db, case.tenant_id, "bi_review", review.id) if _ai_outputs_provider else []
    pack = service.evidence_pack(db, case, review, ai_outputs)
    if format == "html":
        return HTMLResponse(evidence_html.render(pack))
    return pack
