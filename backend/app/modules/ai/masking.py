"""Personal-data masking applied to everything sent to a model.

Two layers: (1) callers send only the fields a task needs (field minimization, see service.py);
(2) everything that is sent passes through `mask` here, which redacts sensitive keys outright and
scrubs free text for SSNs, account numbers, dates of birth, emails, phones and known client names.
"""

import re
from typing import Any

REDACTED = "[REDACTED]"
CLIENT = "[CLIENT]"

SENSITIVE_KEYS = {
    "ssn", "tin", "dob", "date_of_birth", "email", "phone", "name", "first_name", "last_name", "full_name",
    "notes", "account_number", "routing_number", "existing_account_number", "address", "street", "zip",
}

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[SSN]"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[EMAIL]"),
    (re.compile(r"(?<!\w)(?:\+?1[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]\d{3}[\s.-]\d{4}\b"), "[PHONE]"),
    (re.compile(r"\b\d{3}-\d{4}\b"), "[PHONE]"),
    (re.compile(r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b"), "[DATE]"),
    (re.compile(r"\b\d{1,2}/\d{1,2}/(?:19|20)\d{2}\b"), "[DATE]"),
    (re.compile(r"\b[A-Z]{2,4}-\d{6,}\b"), "[ACCOUNT]"),
    (re.compile(r"\b\d{6,}\b"), "[ACCOUNT]"),
]


def mask_text(text: str, known_names: list[str] | None = None) -> str:
    for name in sorted({n for n in (known_names or []) if n and len(n) > 2}, key=len, reverse=True):
        text = re.sub(re.escape(name), CLIENT, text, flags=re.IGNORECASE)
        for part in name.split():
            if len(part) > 2:
                text = re.sub(rf"\b{re.escape(part)}\b", CLIENT, text, flags=re.IGNORECASE)
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text


def mask(value: Any, known_names: list[str] | None = None) -> Any:
    if isinstance(value, dict):
        return {
            k: (REDACTED if k.lower() in SENSITIVE_KEYS and v not in (None, "") else mask(v, known_names))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [mask(v, known_names) for v in value]
    if isinstance(value, str):
        return mask_text(value, known_names)
    return value


def party_names(app_data: dict) -> list[str]:
    names: list[str] = []
    for party in ("insured", "owner", "annuitant"):
        name = (app_data.get(party) or {}).get("name")
        if name:
            names.append(name)
    for group in (app_data.get("beneficiaries") or {}).values():
        if isinstance(group, list):
            names.extend(b.get("name", "") for b in group if isinstance(b, dict))
    return [n for n in names if n]
