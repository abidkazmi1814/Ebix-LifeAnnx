"""Deterministic rules engine: a strict JSON-logic subset plus derived facts.

Pure functions only (no database, clock, randomness or AI). The same rules and facts always
produce the same findings in the same order.

Operators: var, ==, !=, >, >=, <, <=, and, or, !, in, sum, len, age_on. Anything else is
rejected when a rule set is saved, and again at evaluation time.

Semantics (intentionally stricter than json-logic.com):
  - no type coercion: "1" == 1 is false; comparisons involving null or mixed types are false
  - and / or / ! return booleans
  - var supports dotted paths, list indexes and a "*" wildcard that maps over lists
"""

import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

ENGINE_VERSION = "1.0"
OPERATORS = frozenset({"var", "==", "!=", ">", ">=", "<", "<=", "and", "or", "!", "in", "sum", "len", "age_on"})
MAX_DEPTH = 32
SEVERITY_ORDER = {"blocker": 0, "warning": 1, "info": 2}
BLOCKER_PENALTY = 18
WARNING_PENALTY = 6

_MISSING = object()


class RuleLogicError(ValueError):
    pass


# ----------------------------------------------------------------------------- validation


def validate_logic(expr: Any, depth: int = 0) -> None:
    """Raise RuleLogicError for unknown operators or malformed expressions."""
    if depth > MAX_DEPTH:
        raise RuleLogicError("expression nested too deeply")
    if isinstance(expr, dict):
        if len(expr) != 1:
            raise RuleLogicError(f"an operation must have exactly one operator, got {sorted(expr)}")
        ((op, args),) = expr.items()
        if op not in OPERATORS:
            raise RuleLogicError(f"unknown operator '{op}'")
        if op == "var":
            path = args[0] if isinstance(args, list) and args else args
            if not isinstance(path, str):
                raise RuleLogicError("var takes a dotted path string")
            return
        for arg in args if isinstance(args, list) else [args]:
            validate_logic(arg, depth + 1)
        _check_arity(op, args)
    elif isinstance(expr, list):
        for item in expr:
            validate_logic(item, depth + 1)
    elif not (expr is None or isinstance(expr, (str, int, float, bool))):
        raise RuleLogicError(f"unsupported literal of type {type(expr).__name__}")


def _check_arity(op: str, args: Any) -> None:
    n = len(args) if isinstance(args, list) else 1
    fixed = {"==": 2, "!=": 2, ">": 2, ">=": 2, "<": 2, "<=": 2, "in": 2, "age_on": 2, "!": 1, "len": 1}
    if op in fixed and n != fixed[op]:
        raise RuleLogicError(f"'{op}' takes {fixed[op]} argument(s), got {n}")
    if op in ("and", "or", "sum") and n < 1:
        raise RuleLogicError(f"'{op}' needs at least one argument")


# ----------------------------------------------------------------------------- evaluation


def _resolve(data: Any, parts: list[str]) -> Any:
    if not parts:
        return data
    head, rest = parts[0], parts[1:]
    if head == "*":
        if not isinstance(data, list):
            return _MISSING
        out: list[Any] = []
        for item in data:
            value = _resolve(item, rest)
            if value is _MISSING:
                continue
            if isinstance(value, list) and "*" in rest:
                out.extend(value)
            else:
                out.append(value)
        return out
    if isinstance(data, dict):
        return _resolve(data[head], rest) if head in data else _MISSING
    if isinstance(data, list) and head.isdigit():
        idx = int(head)
        return _resolve(data[idx], rest) if idx < len(data) else _MISSING
    return _MISSING


def _truthy(value: Any) -> bool:
    return value not in (None, False, 0, "", []) if not isinstance(value, bool) else value


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _comparable(a: Any, b: Any) -> bool:
    return (_is_number(a) and _is_number(b)) or (isinstance(a, str) and isinstance(b, str))


def _equal(a: Any, b: Any) -> bool:
    if _is_number(a) and _is_number(b):
        return a == b
    return type(a) is type(b) and a == b


def _parse_date(value: Any) -> date | None:
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def age_on(dob: Any, on: Any) -> int | None:
    """Age at last birthday. Carriers that use age-nearest-birthday need a different rule."""
    born, when = _parse_date(dob), _parse_date(on)
    if born is None or when is None or when < born:
        return None
    return when.year - born.year - ((when.month, when.day) < (born.month, born.day))


def evaluate(expr: Any, data: dict, depth: int = 0) -> Any:
    if depth > MAX_DEPTH:
        raise RuleLogicError("expression nested too deeply")
    if isinstance(expr, list):
        return [evaluate(e, data, depth + 1) for e in expr]
    if not isinstance(expr, dict):
        return expr
    if len(expr) != 1:
        raise RuleLogicError("an operation must have exactly one operator")
    ((op, raw),) = expr.items()
    if op not in OPERATORS:
        raise RuleLogicError(f"unknown operator '{op}'")

    if op == "var":
        path, default = (raw[0], raw[1] if len(raw) > 1 else None) if isinstance(raw, list) else (raw, None)
        value = _resolve(data, path.split(".")) if path else data
        return default if value is _MISSING or value is None else value

    args = raw if isinstance(raw, list) else [raw]
    if op == "and":
        return all(_truthy(evaluate(a, data, depth + 1)) for a in args)
    if op == "or":
        return any(_truthy(evaluate(a, data, depth + 1)) for a in args)

    vals = [evaluate(a, data, depth + 1) for a in args]
    match op:
        case "==":
            return _equal(vals[0], vals[1])
        case "!=":
            return not _equal(vals[0], vals[1])
        case ">" | ">=" | "<" | "<=":
            a, b = vals
            if not _comparable(a, b):
                return False
            return {">": a > b, ">=": a >= b, "<": a < b, "<=": a <= b}[op]
        case "!":
            return not _truthy(vals[0])
        case "in":
            needle, hay = vals
            if isinstance(hay, list):
                return any(_equal(needle, h) for h in hay)
            if isinstance(hay, str) and isinstance(needle, str):
                return needle in hay
            return False
        case "sum":
            items: list[Any] = []
            for v in vals:
                items.extend(v if isinstance(v, list) else [v])
            items = [i for i in items if i is not None]
            if not all(_is_number(i) for i in items):
                return None
            return sum(items)
        case "len":
            v = vals[0]
            return len(v) if isinstance(v, (list, str)) else 0
        case "age_on":
            return age_on(vals[0], vals[1])
    raise RuleLogicError(f"unhandled operator '{op}'")  # pragma: no cover


# ----------------------------------------------------------------------------- facts


def word_count(text: Any) -> int:
    return len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’-]*", text)) if isinstance(text, str) else 0


def build_facts(app_data: dict, *, product_type: str, product_line: str, carrier_name: str) -> dict:
    """Input document for rules: app data plus case attributes plus derived facts (engine-versioned)."""
    questions = ((app_data.get("health") or {}).get("questions")) or []
    health_missing = sum(
        1
        for q in questions
        if isinstance(q, dict)
        and str(q.get("answer", "")).strip().lower() == "yes"
        and not str(q.get("details") or "").strip()
    )
    return {
        **app_data,
        "case": {"product_type": product_type, "product_line": product_line, "carrier_name": carrier_name},
        "derived": {
            "health_yes_missing_details": health_missing,
            "bi_rationale_words": word_count((app_data.get("best_interest") or {}).get("rationale")),
        },
    }


def facts_hash(facts: dict) -> str:
    return hashlib.sha256(json.dumps(facts, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


# ----------------------------------------------------------------------------- rule evaluation


@dataclass(frozen=True)
class RuleSpec:
    code: str
    severity: str
    field: str
    applies_to: tuple[str, ...]
    when: Any
    logic: Any
    message: str
    fix: str
    owner: str
    rule_set_id: str
    rule_set_version: int


@dataclass(frozen=True)
class Finding:
    rule_code: str
    rule_version: int
    rule_set_id: str
    severity: str
    field: str
    message: str
    fix: str
    owner: str

    def as_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass(frozen=True)
class Evaluation:
    findings: list[Finding]
    passed: list[str]
    not_applicable: list[str]
    score: int
    blockers: int
    warnings: int


def applies(rule: RuleSpec, product_type: str, product_line: str) -> bool:
    return "*" in rule.applies_to or product_type in rule.applies_to or product_line in rule.applies_to


def score(blockers: int, warnings: int) -> int:
    return max(0, 100 - BLOCKER_PENALTY * blockers - WARNING_PENALTY * warnings)


def evaluate_rules(rules: list[RuleSpec], facts: dict) -> Evaluation:
    product_type = facts["case"]["product_type"]
    product_line = facts["case"]["product_line"]
    findings: list[Finding] = []
    passed: list[str] = []
    not_applicable: list[str] = []
    for rule in sorted(rules, key=lambda r: r.code):
        if not applies(rule, product_type, product_line) or (
            rule.when is not None and not _truthy(evaluate(rule.when, facts))
        ):
            not_applicable.append(rule.code)
            continue
        if _truthy(evaluate(rule.logic, facts)):
            passed.append(rule.code)
            continue
        findings.append(
            Finding(
                rule_code=rule.code,
                rule_version=rule.rule_set_version,
                rule_set_id=rule.rule_set_id,
                severity=rule.severity,
                field=rule.field,
                message=rule.message,
                fix=rule.fix,
                owner=rule.owner,
            )
        )
    findings.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.rule_code))
    blockers = sum(f.severity == "blocker" for f in findings)
    warnings = sum(f.severity == "warning" for f in findings)
    return Evaluation(findings, passed, not_applicable, score(blockers, warnings), blockers, warnings)
