from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal, get_annx_principal, require_action
from annx.shelf.service import user_names
from annx.suitability import engine, service
from annx.suitability.schemas import (
    ConfigOut,
    EvaluateOut,
    EvaluateRequest,
    GroupCreate,
    GroupOut,
    GroupUpdate,
    HistoryOut,
    QuestionCreate,
    QuestionOut,
    QuestionUpdate,
    StopCreate,
    StopOut,
    StopUpdate,
)
from app.core.deps import get_db
from app.core.errors import PermissionDenied

router = APIRouter(tags=["suitability"])
admin = require_action("suitability.manage")
READERS = ("suitability.manage", "transaction.create", "review.queue")
EVALUATORS = ("suitability.manage", "transaction.validate")
RULES = {
    "PD-02": "A group's score is the sum of the chosen answers' scores; the case score is the sum of group scores",
    "PD-03": "A group sends the case to review when its score is above its threshold",
    "PD-20": "Hidden questions are not required and not scored; conditions may use only earlier answers",
    "BR-SUI-02": "An AutoFail answer forces review",
    "BR-SUI-04": "A Warning answer is shown to the reviewer and never blocks submission",
}


def _any_of(actions: tuple[str, ...]):  # noqa: ANN202
    def _dep(p: AnnxPrincipal = Depends(get_annx_principal)) -> AnnxPrincipal:
        if not any(p.can(a) for a in actions):
            raise PermissionDenied(f"this needs one of: {', '.join(actions)}")
        return p

    return _dep


def _config(db: Session, tenant_id: str) -> ConfigOut:
    qs = service.questions(db, tenant_id)
    out = []
    for g in service.groups(db, tenant_id):
        out.append(GroupOut.model_validate(g).model_copy(update={
            "questions": [QuestionOut.model_validate(q) for q in qs if q.group_id == g.id]}))
    return ConfigOut(groups=out, review_stops=[StopOut.model_validate(s) for s in service.review_stops(db, tenant_id)],
                     facts=engine.FACT_PATHS, rules=RULES)


@router.get("/suitability/config", response_model=ConfigOut)
def get_config(p: AnnxPrincipal = Depends(_any_of(READERS)), db: Session = Depends(get_db)) -> ConfigOut:
    return _config(db, p.tenant_id)


@router.post("/question-groups", response_model=GroupOut, status_code=201)
def create_group(body: GroupCreate, p: AnnxPrincipal = Depends(admin), db: Session = Depends(get_db)) -> object:
    g = service.create_group(db, p, **body.model_dump())
    db.commit()
    return g


@router.patch("/question-groups/{group_id}", response_model=GroupOut)
def update_group(group_id: str, body: GroupUpdate, p: AnnxPrincipal = Depends(admin),
                 db: Session = Depends(get_db)) -> object:
    g = service.update_group(db, p, group_id, **body.model_dump())
    db.commit()
    return g


@router.post("/questions", response_model=QuestionOut, status_code=201)
def create_question(body: QuestionCreate, p: AnnxPrincipal = Depends(admin), db: Session = Depends(get_db)) -> object:
    q = service.create_question(db, p, **body.model_dump())
    db.commit()
    return q


@router.patch("/questions/{question_id}", response_model=QuestionOut)
def update_question(question_id: str, body: QuestionUpdate, p: AnnxPrincipal = Depends(admin),
                    db: Session = Depends(get_db)) -> object:
    changes = body.model_dump(exclude_unset=True)
    note = changes.pop("note", "")
    q = service.update_question(db, p, question_id, note=note, **changes)
    db.commit()
    return q


@router.post("/review-stops", response_model=StopOut, status_code=201)
def create_stop(body: StopCreate, p: AnnxPrincipal = Depends(admin), db: Session = Depends(get_db)) -> object:
    s = service.create_stop(db, p, **body.model_dump())
    db.commit()
    return s


@router.get("/review-stops", response_model=list[StopOut])
def list_stops(p: AnnxPrincipal = Depends(_any_of(READERS)), db: Session = Depends(get_db)) -> list:
    return service.review_stops(db, p.tenant_id)


@router.patch("/review-stops/{stop_id}", response_model=StopOut)
def update_stop(stop_id: str, body: StopUpdate, p: AnnxPrincipal = Depends(admin),
                db: Session = Depends(get_db)) -> object:
    s = service.update_stop(db, p, stop_id, **body.model_dump())
    db.commit()
    return s


@router.get("/suitability/history", response_model=list[HistoryOut])
def get_history(entity_id: str | None = Query(None), p: AnnxPrincipal = Depends(admin),
                db: Session = Depends(get_db)) -> list[HistoryOut]:
    rows = service.history(db, p.tenant_id, entity_id)
    names = user_names(db, p.tenant_id, {r.changed_by for r in rows})
    return [HistoryOut.model_validate(r).model_copy(update={"changed_by_name": names.get(r.changed_by or "",
                                                                                         "System")}) for r in rows]


@router.post("/suitability/evaluate", response_model=EvaluateOut)
def evaluate(body: EvaluateRequest, p: AnnxPrincipal = Depends(_any_of(EVALUATORS)),
             db: Session = Depends(get_db)) -> EvaluateOut:
    """Score answers against the firm's questions without saving anything (the compliance try-out, and the same
    scoring validation uses)."""
    result, stop = service.evaluate(db, p.tenant_id, body.facts, body.answers)
    return EvaluateOut(score=result.score, groups=[g.__dict__ for g in result.groups],
                       auto_fail=[f.__dict__ for f in result.auto_fail], warnings=[f.__dict__ for f in result.warnings],
                       errors=[e.__dict__ for e in result.errors], shown=result.shown,
                       review_required=result.review_required,
                       review_stop=StopOut.model_validate(stop) if stop and result.review_required else None,
                       reasons=result.reasons)
