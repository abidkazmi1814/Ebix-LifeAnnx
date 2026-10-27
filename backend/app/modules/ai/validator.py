"""Validates every model answer before anyone sees it.

An answer is rejected when it is not JSON with the expected fields, does not cover every finding /
failed check, mentions a rule code that does not exist, or uses decision ("verdict") language.
"""

import json
import re
from collections.abc import Iterator
from typing import Any

from app.modules.ai.prompts import TEMPLATES

CODE_RE = re.compile(r"\b[A-Z]{2,}(?:-[A-Z0-9]+)+\b")
VERDICT_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\b(?:is|are|was|were|appears?|seems?|looks?)\s+(?:\w+\s+)?(?:suitable|appropriate)\b",
        r"\bsuitable\s+for\s+(?:the|this|your)\s+(?:client|consumer|customer)\b",
        r"\b(?:is|are|was)\s+in\s+the\s+(?:client|consumer|customer)['’]?s?\s+best\s+interests?\b",
        r"\bmeets?\s+(?:the\s+)?best[- ]interest\s+(?:standard|obligation|requirements?)\b",
        r"\b(?:approved|approve|approves|declined|declines|decline)\b",
        r"\bwill\s+be\s+issued\b",
        r"\brecommend(?:s|ed)?\s+(?:approval|approving|declining|denial)\b",
    )
]


class OutputInvalid(ValueError):
    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


def _strings(value: Any) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from _strings(v)
    elif isinstance(value, list):
        for v in value:
            yield from _strings(v)


def _check_schema(value: Any, schema: dict, path: str, errors: list[str]) -> None:
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            errors.append(f"{path or 'answer'} must be an object")
            return
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"missing field {path}{key}")
        extra = set(value) - set(schema.get("properties", {}))
        if extra and schema.get("additionalProperties") is False:
            errors.append(f"unexpected fields {sorted(extra)} at {path or 'answer'}")
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                _check_schema(value[key], sub, f"{path}{key}.", errors)
    elif kind == "array":
        if not isinstance(value, list):
            errors.append(f"{path.rstrip('.')} must be a list")
            return
        for i, item in enumerate(value):
            _check_schema(item, schema.get("items", {}), f"{path}{i}.", errors)
    elif kind == "string":
        if not isinstance(value, str):
            errors.append(f"{path.rstrip('.')} must be a string")
        elif "enum" in schema and value not in schema["enum"]:
            errors.append(f"{path.rstrip('.')} must be one of {schema['enum']}")


def validate(task: str, raw: str, ctx: dict, allowed_codes: set[str]) -> dict:
    """Return the parsed answer or raise OutputInvalid. `allowed_codes` = every code that may be mentioned."""
    try:
        answer = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        raise OutputInvalid(["answer is not valid JSON"]) from None

    errors: list[str] = []
    _check_schema(answer, TEMPLATES[task].schema, "", errors)
    if errors:
        raise OutputInvalid(errors)

    allowed = set(allowed_codes) | {ctx.get("case_number") or ""}
    invented = sorted({c for s in _strings(answer) for c in CODE_RE.findall(s)} - allowed)
    if invented:
        errors.append(f"mentions unknown codes {invented}")
    bad_sources = sorted(set(answer.get("sources", [])) - allowed)
    if bad_sources:
        errors.append(f"cites unknown sources {bad_sources}")
    if not answer.get("sources") and _expected_codes(task, ctx):
        errors.append("cites no sources")

    expected = _expected_codes(task, ctx)
    if task == "nigo_explain":
        covered = [f["rule_code"] for f in answer["findings"]]
    elif task == "agent_message":
        covered = answer["covered_rule_codes"]
        not_in_body = [c for c in expected if c not in answer["body"]]
        if not_in_body:
            errors.append(f"message body does not mention {not_in_body}")
    else:
        covered = [g["check_code"] for g in answer["gaps"]]
        if any(g["check_code"] not in allowed and g["check_code"] != "GENERAL" for g in answer["gaps"]):
            errors.append("gap uses an unknown check_code")
    missing = sorted(set(expected) - set(covered))
    if missing:
        errors.append(f"does not cover {missing}")
    if task in ("nigo_explain", "agent_message"):
        extra = sorted(set(covered) - set(expected))
        if extra:
            errors.append(f"covers codes that are not findings {extra}")

    for text in _strings(answer):
        for pattern in VERDICT_PATTERNS:
            match = pattern.search(text)
            if match:
                errors.append(f"uses verdict language: '{match.group(0)}'")
                break

    if errors:
        raise OutputInvalid(errors)
    return answer


def _expected_codes(task: str, ctx: dict) -> list[str]:
    if task in ("nigo_explain", "agent_message"):
        return [f["rule_code"] for f in ctx.get("findings", [])]
    return [c["code"] for c in ctx.get("check_results", []) if not c["passed"]]
