"""Model gateway for Annx: call the provider → validate → retry once → rule-based fallback (LA-AI-09, LA-AI-10).

It always returns an output, so an outage or AI being switched off never blocks a workflow. Providers receive only
the already-minimized and masked payload. Verdict patterns are LifeAnnx's (reused read-only); the code pattern here
also allows underscores, which Annx codes use (e.g. SUIT-TIME_HORIZON-WARN).
"""

import hashlib
import json
import re
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, Protocol

from annx.ai import prompts
from app.modules.ai.providers import AIDisabled, ProviderError, ProviderReply
from app.modules.ai.validator import VERDICT_PATTERNS

CODE_RE = re.compile(r"\b[A-Z]{2,}(?:-[A-Z0-9_]+)+\b")
MAX_ATTEMPTS = 2


class Provider(Protocol):
    name: str

    def complete(self, task: str, system: str, user: str, payload: dict, schema: dict) -> ProviderReply: ...


class OfflineProvider:
    """Deterministic, no network: the rule-based renderer as the 'model' (demos, CI, air-gapped)."""

    name = "offline"
    model = "annx-offline-deterministic-v1"

    def complete(self, task: str, system: str, user: str, payload: dict, schema: dict) -> ProviderReply:
        return ProviderReply(json.dumps(prompts.render_rule_based(task, payload)), self.model)


class OffProvider:
    name = "off"
    model = ""

    def complete(self, task: str, system: str, user: str, payload: dict, schema: dict) -> ProviderReply:
        raise AIDisabled("AI is switched off (ANNX_AI_PROVIDER=off)")


def build_provider(settings: Any) -> Provider:  # noqa: ANN401 — AnnxSettings
    if settings.ai_provider == "off":
        return OffProvider()
    if settings.ai_provider == "anthropic":
        from app.modules.ai.providers import AnthropicProvider  # reused read-only; reads the same setting names

        return AnthropicProvider(settings)
    return OfflineProvider()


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


def _schema(value: Any, schema: dict, path: str, errors: list[str]) -> None:
    kind = schema.get("type")
    if kind == "object":
        if not isinstance(value, dict):
            errors.append(f"{path or 'answer'} must be an object")
            return
        errors += [f"missing field {path}{k}" for k in schema.get("required", []) if k not in value]
        extra = set(value) - set(schema.get("properties", {}))
        if extra and schema.get("additionalProperties") is False:
            errors.append(f"unexpected fields {sorted(extra)} at {path or 'answer'}")
        for key, sub in schema.get("properties", {}).items():
            if key in value:
                _schema(value[key], sub, f"{path}{key}.", errors)
    elif kind == "array":
        if not isinstance(value, list):
            errors.append(f"{path.rstrip('.')} must be a list")
            return
        for i, item in enumerate(value):
            _schema(item, schema.get("items", {}), f"{path}{i}.", errors)
    elif kind == "string":
        if not isinstance(value, str):
            errors.append(f"{path.rstrip('.')} must be a string")
        elif "enum" in schema and value not in schema["enum"]:
            errors.append(f"{path.rstrip('.')} must be one of {schema['enum']}")


def expected_codes(task: str, ctx: dict) -> list[str]:
    if task == "nigo_explanation":
        return [r["code"] for r in ctx.get("results", [])]
    return [c["code"] for c in ctx.get("checks", []) if not c["passed"]]


def validate(task: str, raw: str, ctx: dict, allowed: set[str]) -> dict:
    """Schema, every expected code covered, no unknown codes, no verdict language (BR-AI-08, BR-AI-09)."""
    try:
        answer = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        raise OutputInvalid(["answer is not valid JSON"]) from None
    errors: list[str] = []
    _schema(answer, prompts.TEMPLATES[task].schema, "", errors)
    if errors:
        raise OutputInvalid(errors)
    invented = sorted({c for s in _strings(answer) for c in CODE_RE.findall(s)} - allowed)
    if invented:
        errors.append(f"mentions unknown codes {invented}")
    unknown_sources = sorted(set(answer["sources"]) - allowed)
    if unknown_sources:
        errors.append(f"cites unknown sources {unknown_sources}")
    expected = expected_codes(task, ctx)
    if expected and not answer["sources"]:
        errors.append("cites no sources")
    entries = answer["items"] if task == "nigo_explanation" else answer["gaps"]
    covered = [e["code"] for e in entries]
    missing = sorted(set(expected) - set(covered))
    if missing:
        errors.append(f"does not cover {missing}")
    extra = sorted(set(covered) - set(expected))
    if extra:
        errors.append(f"covers codes that are not in the results {extra}")
    for text in _strings(answer):
        for pattern in VERDICT_PATTERNS:
            match = pattern.search(text)
            if match:
                errors.append(f"uses verdict language: '{match.group(0)}'")
                break
    if errors:
        raise OutputInvalid(errors)
    return answer


@dataclass
class Result:
    status: str  # succeeded | fallback
    output: dict
    generated_by: str
    label: str
    provider: str
    model: str
    prompt_version: str
    prompt_sha256: str
    attempts: int
    latency_ms: int
    errors: list[str] = field(default_factory=list)


def run(task: str, payload: dict, allowed: set[str], provider: Provider) -> Result:
    t = prompts.TEMPLATES[task]
    system, user = prompts.system_prompt(task), prompts.user_prompt(payload)
    prompt_hash = hashlib.sha256((system + "\n" + user).encode()).hexdigest()
    errors: list[str] = []
    attempts, started, model = 0, time.perf_counter(), getattr(provider, "model", provider.name)
    while attempts < MAX_ATTEMPTS:
        attempts += 1
        try:
            reply = provider.complete(task, system, user, payload, t.schema)
            model = reply.model
            answer = validate(task, reply.text, payload, allowed)
        except AIDisabled as exc:
            errors.append(str(exc))
            break
        except ProviderError as exc:
            errors.append(f"attempt {attempts}: {exc}")
            continue
        except OutputInvalid as exc:
            errors.append(f"attempt {attempts}: invalid answer: {exc}")
            continue
        return Result("succeeded", answer, "ai", prompts.AI_LABEL, provider.name, model, t.version, prompt_hash,
                      attempts, int((time.perf_counter() - started) * 1000), errors)
    return Result("fallback", prompts.render_rule_based(task, payload), "rules_fallback", prompts.FALLBACK_LABEL,
                  provider.name, model, t.version, prompt_hash, attempts,
                  int((time.perf_counter() - started) * 1000), errors)
