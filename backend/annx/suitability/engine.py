"""Suitability scoring and review-stop routing (SPEC FR-16, US-08, US-17; BR-SUI-01…05; LA-VAL-04, LA-VAL-05).

Pure functions: the same configuration, facts and answers always give the same result. Undefined in the
specification and set by prototype defaults:
  - PD-02 (G-28): a group's score is the sum of the scores of the chosen answers; the case score is the sum of the
    group scores.
  - PD-03 (Q-28): a group routes the case to review when its score is *above* its threshold.
  - PD-20: questions are taken in order; a hidden question is neither required nor scored, and its answer is
    ignored; a condition sees only the answers of questions before it.
"""

from dataclasses import dataclass, field
from typing import Any

from app.modules.rules.engine import RuleLogicError, evaluate, validate_logic

# Facts a display or required condition may use, besides answers.<QUESTION_CODE>. They are filled from the
# transaction at validation (increment 6).
FACT_PATHS = {
    "transaction.type": "new_business or subsequent_premium",
    "product.type": "fia or myga",
    "product.code": "carrier product code",
    "state": "two-letter state of the application",
    "owner.age": "owner age in years",
    "annuitant.age": "annuitant age in years",
    "premium": "premium amount",
    "plan": "plan type, e.g. non_qualified",
}


@dataclass(frozen=True)
class OptionSpec:
    code: str
    label: str
    score: int
    flag: str


@dataclass(frozen=True)
class QuestionSpec:
    code: str
    text: str
    kind: str
    options: tuple[OptionSpec, ...]
    required: bool = True
    display_condition: dict | None = None
    required_condition: dict | None = None


@dataclass(frozen=True)
class GroupSpec:
    code: str
    name: str
    threshold: int | None
    questions: tuple[QuestionSpec, ...]


@dataclass
class GroupResult:
    code: str
    name: str
    score: int
    threshold: int | None
    routes: bool


@dataclass
class Flagged:
    question_code: str
    question: str
    answer: str
    flag: str


@dataclass
class Issue:
    question_code: str
    message: str


@dataclass
class Result:
    score: int
    groups: list[GroupResult]
    auto_fail: list[Flagged]
    warnings: list[Flagged]
    errors: list[Issue]  # missing required answers, unknown options
    shown: list[str]  # codes of the questions shown, in order
    review_required: bool
    reasons: list[str] = field(default_factory=list)
    required: list[str] = field(default_factory=list)  # codes of the shown questions that must be answered


def condition_paths(expr: Any) -> set[str]:
    """Every `var` path used in a JSON-logic expression."""
    out: set[str] = set()
    if isinstance(expr, dict):
        for op, args in expr.items():
            if op == "var":
                path = args[0] if isinstance(args, list) and args else args
                if isinstance(path, str):
                    out.add(path)
            else:
                for a in args if isinstance(args, list) else [args]:
                    out |= condition_paths(a)
    elif isinstance(expr, list):
        for a in expr:
            out |= condition_paths(a)
    return out


def check_condition(expr: Any, earlier_codes: set[str]) -> list[str]:
    """Problems with a condition: unknown operators, unknown facts, or answers to questions not asked before it."""
    if expr is None:
        return []
    try:
        validate_logic(expr)
    except RuleLogicError as exc:
        return [str(exc)]
    problems = []
    for path in sorted(condition_paths(expr)):
        if path.startswith("answers."):
            code = path.removeprefix("answers.")
            if code not in earlier_codes:
                problems.append(f"'{path}' must refer to a question asked before this one")
        elif path not in FACT_PATHS:
            problems.append(f"unknown fact '{path}'; use one of {', '.join(sorted(FACT_PATHS))} or answers.<CODE>")
    return problems


def _true(expr: dict | None, data: dict, default: bool) -> bool:
    if expr is None:
        return default
    try:
        return bool(evaluate(expr, data))
    except RuleLogicError:
        return default


def score(groups: list[GroupSpec], facts: dict, answers: dict[str, Any], *, stop_name: str | None) -> Result:
    """Score the answers. `answers` maps question code → option code (single choice) or list of codes (multiple)."""
    data: dict[str, Any] = {**_nest(facts), "answers": {}}
    group_results, auto_fail, warnings, errors, shown, required = [], [], [], [], [], []
    for g in groups:
        total = 0
        for q in g.questions:
            if not _true(q.display_condition, data, True):
                continue
            shown.append(q.code)
            if _true(q.required_condition, data, q.required):
                required.append(q.code)
            raw = answers.get(q.code)
            chosen = [raw] if isinstance(raw, str) else list(raw or [])
            by_code = {o.code: o for o in q.options}
            unknown = [c for c in chosen if c not in by_code]
            if unknown:
                errors.append(Issue(q.code, f"unknown answer {', '.join(unknown)}"))
                chosen = [c for c in chosen if c in by_code]
            if q.kind == "single_choice" and len(chosen) > 1:
                errors.append(Issue(q.code, "choose one answer"))
                chosen = chosen[:1]
            if not chosen:
                if q.code in required:
                    errors.append(Issue(q.code, f"answer required: {q.text}"))
                continue
            data["answers"][q.code] = chosen[0] if q.kind == "single_choice" else chosen
            for c in chosen:
                o = by_code[c]
                total += o.score
                if o.flag == "auto_fail":
                    auto_fail.append(Flagged(q.code, q.text, o.label, o.flag))
                elif o.flag == "warning":
                    warnings.append(Flagged(q.code, q.text, o.label, o.flag))
        routes = g.threshold is not None and total > g.threshold  # PD-03: above the threshold
        group_results.append(GroupResult(g.code, g.name, total, g.threshold, routes))

    reasons = [f"answer '{f.answer}' to “{f.question}” is flagged AutoFail" for f in auto_fail]
    reasons += [f"{r.name} scored {r.score}, above its threshold of {r.threshold}" for r in group_results if r.routes]
    review = bool(reasons)
    if review and stop_name is None:
        reasons.append("no active review stop is configured")
    return Result(score=sum(r.score for r in group_results), groups=group_results, auto_fail=auto_fail,
                  warnings=warnings, errors=errors, shown=shown, review_required=review, reasons=reasons,
                  required=required)


def _nest(facts: dict) -> dict:
    """{"owner.age": 70} → {"owner": {"age": 70}} so conditions use dotted paths."""
    out: dict[str, Any] = {}
    for key, value in facts.items():
        node = out
        *parents, last = key.split(".")
        for p in parents:
            node = node.setdefault(p, {})
        node[last] = value
    return out
