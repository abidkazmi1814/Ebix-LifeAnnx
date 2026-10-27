"""Suitability configuration (SPEC FR-16, US-17; LA-QST-05…09) and scoring against it.

Changes need `suitability.manage` across all business units (the questions apply to the whole firm). Every change
bumps the item's version, writes a snapshot to the history table and an audit event.
"""

import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal
from annx.review import notifications
from annx.suitability import engine
from annx.suitability.models import (
    AnswerFlag,
    ConfigHistory,
    Question,
    QuestionGroup,
    QuestionKind,
    ReviewStop,
)
from app.core.db import get_scoped
from app.core.errors import ConflictError, PermissionDenied, ValidationFailed
from app.modules.audit import service as audit

CODE = re.compile(r"^[A-Z][A-Z0-9_]{1,39}$")
OPTION_CODE = re.compile(r"^[a-z0-9][a-z0-9_]{0,39}$")
MAX_SCORE = 1000


def _require(p: AnnxPrincipal) -> None:
    if p.units_for("suitability.manage") is not None:
        raise PermissionDenied("suitability questions apply to the whole firm; this needs 'suitability.manage' "
                               "across all business units")


def _snapshot(obj: Question | QuestionGroup | ReviewStop) -> dict:
    cols = [c.name for c in obj.__table__.columns if c.name not in ("tenant_id", "created_at")]
    return {c: getattr(obj, c) for c in cols}


ENTITY = {Question: "question", QuestionGroup: "question_group", ReviewStop: "review_stop"}


def _record(db: Session, p: AnnxPrincipal, obj: Question | QuestionGroup | ReviewStop, action: str,
            note: str = "") -> None:
    db.flush()
    kind = ENTITY[type(obj)]
    position = db.scalar(select(func.count()).select_from(ConfigHistory)
                         .where(ConfigHistory.tenant_id == p.tenant_id)) or 0
    snap = _snapshot(obj)
    db.add(ConfigHistory(tenant_id=p.tenant_id, position=position, entity_type=kind, entity_id=obj.id,
                         version=obj.version, action=action, snapshot=snap, changed_by=p.user_id or None,
                         note=note[:300]))
    db.flush()
    audit.record(db, tenant_id=p.tenant_id, action=f"annx.{kind}.{action}", entity_type=kind, entity_id=obj.id,
                 payload={"version": obj.version, "code": obj.code, "note": note},
                 actor_id=p.user_id or None, actor_kind="user" if p.user_id else "system")
    if kind == "question":
        notifications.change_alert(db, p.tenant_id, "question_change",
                                   f"Client question {action}: {obj.code} (v{obj.version})", note or obj.text,
                                   p.user_id or None)


def _code(code: str) -> str:
    code = code.strip().upper()
    if not CODE.match(code):
        raise ValidationFailed("codes start with a letter and use A–Z, 0–9 and _ (2–40 characters)")
    return code


# ---------------------------------------------------------------------------- groups


def groups(db: Session, tenant_id: str, include_retired: bool = True) -> list[QuestionGroup]:
    q = select(QuestionGroup).where(QuestionGroup.tenant_id == tenant_id)
    if not include_retired:
        q = q.where(QuestionGroup.active.is_(True))
    return list(db.scalars(q.order_by(QuestionGroup.position, QuestionGroup.code)))


def _threshold(value: int | None) -> int | None:
    if value is not None and not 0 <= value <= MAX_SCORE:
        raise ValidationFailed(f"the threshold must be between 0 and {MAX_SCORE}, or empty for no score routing")
    return value


def create_group(db: Session, p: AnnxPrincipal, *, code: str, name: str, threshold: int | None,
                 position: int | None = None, note: str = "") -> QuestionGroup:
    _require(p)
    code = _code(code)
    if db.scalar(select(QuestionGroup.id).where(QuestionGroup.tenant_id == p.tenant_id, QuestionGroup.code == code)):
        raise ConflictError(f"a question group with code {code} already exists")
    if position is None:
        position = (db.scalar(select(func.max(QuestionGroup.position))
                              .where(QuestionGroup.tenant_id == p.tenant_id)) or 0) + 10
    g = QuestionGroup(tenant_id=p.tenant_id, code=code, name=name.strip(), threshold=_threshold(threshold),
                      position=position, active=True, version=1)
    db.add(g)
    _record(db, p, g, "created", note)
    return g


def update_group(db: Session, p: AnnxPrincipal, group_id: str, *, name: str | None = None,
                 threshold: int | None = None, clear_threshold: bool = False, position: int | None = None,
                 active: bool | None = None, note: str = "") -> QuestionGroup:
    _require(p)
    g = get_scoped(db, QuestionGroup, group_id, p.tenant_id)
    before = _snapshot(g)
    if name is not None:
        g.name = name.strip()
    if clear_threshold:
        g.threshold = None
    elif threshold is not None:
        g.threshold = _threshold(threshold)
    if position is not None:
        g.position = position
    action = "changed"
    if active is not None and active != g.active:
        g.active, action = active, ("reactivated" if active else "retired")
    if _snapshot(g) == before:
        raise ConflictError("nothing changed")
    g.version += 1
    _record(db, p, g, action, note)
    return g


# ---------------------------------------------------------------------------- questions


def questions(db: Session, tenant_id: str, include_retired: bool = True) -> list[Question]:
    q = select(Question).join(QuestionGroup, QuestionGroup.id == Question.group_id).where(
        Question.tenant_id == tenant_id)
    if not include_retired:
        q = q.where(Question.active.is_(True), QuestionGroup.active.is_(True))
    return list(db.scalars(q.order_by(QuestionGroup.position, QuestionGroup.code, Question.position, Question.code)))


def _clean_options(kind: str, options: list[dict]) -> list[dict]:
    if kind not in QuestionKind.__members__.values():
        raise ValidationFailed(f"unknown question kind {kind!r}")
    minimum = 2 if kind == QuestionKind.SINGLE_CHOICE else 1
    if len(options) < minimum:
        raise ValidationFailed(f"a {kind.replace('_', ' ')} question needs at least {minimum} answer options")
    out, seen = [], set()
    for i, o in enumerate(options):
        code = str(o.get("code", "")).strip().lower()
        label = str(o.get("label", "")).strip()
        flag = o.get("flag") or AnswerFlag.NONE
        score = o.get("score", 0)
        if not OPTION_CODE.match(code):
            raise ValidationFailed(f"option {i + 1}: codes use a–z, 0–9 and _")
        if code in seen:
            raise ValidationFailed(f"option code {code} is used twice")
        if not label:
            raise ValidationFailed(f"option {i + 1}: a label is required")
        if flag not in AnswerFlag.__members__.values():
            raise ValidationFailed(f"option {code}: unknown flag {flag!r}")
        if not isinstance(score, int) or isinstance(score, bool) or not 0 <= score <= MAX_SCORE:
            raise ValidationFailed(f"option {code}: the score must be a whole number from 0 to {MAX_SCORE}")
        seen.add(code)
        out.append({"code": code, "label": label[:200], "score": score, "flag": str(flag)})
    return out


def _earlier_codes(db: Session, tenant_id: str, group: QuestionGroup, position: int, own_id: str | None) -> set[str]:
    """Codes of the active questions asked before a question at this group and position."""
    out = set()
    for q in questions(db, tenant_id, include_retired=False):
        if q.id == own_id:
            continue
        qg = get_scoped(db, QuestionGroup, q.group_id, tenant_id)
        if (qg.position, qg.code, q.position) < (group.position, group.code, position):
            out.add(q.code)
    return out


def _check_conditions(db: Session, tenant_id: str, group: QuestionGroup, position: int, own_id: str | None,
                      display: dict | None, required: dict | None) -> None:
    earlier = _earlier_codes(db, tenant_id, group, position, own_id)
    problems = [f"display condition: {m}" for m in engine.check_condition(display, earlier)]
    problems += [f"required condition: {m}" for m in engine.check_condition(required, earlier)]
    if problems:
        raise ValidationFailed("invalid condition", {"errors": [{"field": "condition", "message": m}
                                                                for m in problems]})


def create_question(db: Session, p: AnnxPrincipal, *, group_id: str, code: str, text: str, kind: str,
                    options: list[dict], required: bool = True, help_text: str = "",
                    display_condition: dict | None = None, required_condition: dict | None = None,
                    position: int | None = None, note: str = "") -> Question:
    _require(p)
    group = get_scoped(db, QuestionGroup, group_id, p.tenant_id)
    code = _code(code)
    if db.scalar(select(Question.id).where(Question.tenant_id == p.tenant_id, Question.code == code)):
        raise ConflictError(f"a question with code {code} already exists")
    if position is None:
        position = (db.scalar(select(func.max(Question.position)).where(
            Question.tenant_id == p.tenant_id, Question.group_id == group.id)) or 0) + 10
    clean = _clean_options(kind, options)
    _check_conditions(db, p.tenant_id, group, position, None, display_condition, required_condition)
    q = Question(tenant_id=p.tenant_id, group_id=group.id, code=code, text=text.strip(), help_text=help_text.strip(),
                 kind=kind, options=clean, required=required, display_condition=display_condition,
                 required_condition=required_condition, position=position, active=True, version=1)
    db.add(q)
    _record(db, p, q, "created", note)
    return q


def update_question(db: Session, p: AnnxPrincipal, question_id: str, *, note: str = "", **changes: object) -> Question:
    """Change any of: group_id, text, help_text, kind, options, required, display_condition, required_condition,
    position, active. The code never changes (answers are stored against it)."""
    _require(p)
    q = get_scoped(db, Question, question_id, p.tenant_id)
    before = _snapshot(q)
    if "group_id" in changes:
        q.group_id = get_scoped(db, QuestionGroup, str(changes["group_id"]), p.tenant_id).id
    for attr in ("text", "help_text"):
        if attr in changes:
            setattr(q, attr, str(changes[attr]).strip())
    for attr in ("required", "display_condition", "required_condition", "position"):
        if attr in changes:
            setattr(q, attr, changes[attr])
    if "kind" in changes or "options" in changes:
        q.kind = str(changes.get("kind", q.kind))
        q.options = _clean_options(q.kind, list(changes.get("options", q.options)))  # type: ignore[arg-type]
    action = "changed"
    if "active" in changes and changes["active"] != q.active:
        q.active = bool(changes["active"])
        action = "reactivated" if q.active else "retired"
    if q.active:
        group = get_scoped(db, QuestionGroup, q.group_id, p.tenant_id)
        _check_conditions(db, p.tenant_id, group, q.position, q.id, q.display_condition, q.required_condition)
    if not q.active:
        dependants = [d.code for d in questions(db, p.tenant_id, include_retired=False) if d.id != q.id and
                      f"answers.{q.code}" in engine.condition_paths([d.display_condition, d.required_condition])]
        if dependants:
            raise ConflictError(f"questions {', '.join(dependants)} use the answer to {q.code} in a condition")
    if _snapshot(q) == before:
        raise ConflictError("nothing changed")
    q.version += 1
    _record(db, p, q, action, note)
    return q


# ---------------------------------------------------------------------------- review stops


def review_stops(db: Session, tenant_id: str) -> list[ReviewStop]:
    return list(db.scalars(select(ReviewStop).where(ReviewStop.tenant_id == tenant_id).order_by(ReviewStop.code)))


def active_stop(db: Session, tenant_id: str) -> ReviewStop | None:
    return db.scalar(select(ReviewStop).where(ReviewStop.tenant_id == tenant_id, ReviewStop.active.is_(True)))


def _one_active(db: Session, tenant_id: str, own_id: str | None) -> None:
    other = active_stop(db, tenant_id)
    if other is not None and other.id != own_id:
        raise ConflictError(f"the MVP has one review stop ({other.name} is active); retire it first (LA-REV-07)")


def create_stop(db: Session, p: AnnxPrincipal, *, code: str, name: str, description: str = "",
                note: str = "") -> ReviewStop:
    _require(p)
    code = _code(code)
    if db.scalar(select(ReviewStop.id).where(ReviewStop.tenant_id == p.tenant_id, ReviewStop.code == code)):
        raise ConflictError(f"a review stop with code {code} already exists")
    _one_active(db, p.tenant_id, None)
    s = ReviewStop(tenant_id=p.tenant_id, code=code, name=name.strip(), description=description.strip(), active=True,
                   version=1)
    db.add(s)
    _record(db, p, s, "created", note)
    return s


def update_stop(db: Session, p: AnnxPrincipal, stop_id: str, *, name: str | None = None,
                description: str | None = None, active: bool | None = None, note: str = "") -> ReviewStop:
    _require(p)
    s = get_scoped(db, ReviewStop, stop_id, p.tenant_id)
    before = _snapshot(s)
    if name is not None:
        s.name = name.strip()
    if description is not None:
        s.description = description.strip()
    action = "changed"
    if active is not None and active != s.active:
        if active:
            _one_active(db, p.tenant_id, s.id)
        s.active, action = active, ("reactivated" if active else "retired")
    if _snapshot(s) == before:
        raise ConflictError("nothing changed")
    s.version += 1
    _record(db, p, s, action, note)
    return s


# ---------------------------------------------------------------------------- history and scoring


def history(db: Session, tenant_id: str, entity_id: str | None = None) -> list[ConfigHistory]:
    q = select(ConfigHistory).where(ConfigHistory.tenant_id == tenant_id)
    if entity_id:
        q = q.where(ConfigHistory.entity_id == entity_id)
    return list(db.scalars(q.order_by(ConfigHistory.position.desc())))


def specs(db: Session, tenant_id: str) -> list[engine.GroupSpec]:
    """The active configuration as engine input."""
    by_group: dict[str, list[engine.QuestionSpec]] = {}
    for q in questions(db, tenant_id, include_retired=False):
        by_group.setdefault(q.group_id, []).append(engine.QuestionSpec(
            code=q.code, text=q.text, kind=q.kind, required=q.required, display_condition=q.display_condition,
            required_condition=q.required_condition,
            options=tuple(engine.OptionSpec(o["code"], o["label"], o["score"], o["flag"]) for o in q.options)))
    return [engine.GroupSpec(g.code, g.name, g.threshold, tuple(by_group.get(g.id, [])))
            for g in groups(db, tenant_id, include_retired=False)]


def evaluate(db: Session, tenant_id: str, facts: dict, answers: dict) -> tuple[engine.Result, ReviewStop | None]:
    stop = active_stop(db, tenant_id)
    result = engine.score(specs(db, tenant_id), facts, answers, stop_name=stop.name if stop else None)
    return result, stop
