"""Model gateway: mask → call provider → validate → retry once → rule-based fallback.

The gateway always returns an output, so a model outage or AI being switched off never blocks
the workflow. It never touches rule results: it only reads the context it is given.
"""

import hashlib
import time
from dataclasses import dataclass, field

from app.modules.ai import prompts
from app.modules.ai.providers import AIDisabled, Provider, ProviderError
from app.modules.ai.validator import OutputInvalid, validate

MAX_ATTEMPTS = 2  # first try + one retry


@dataclass
class GatewayResult:
    status: str  # succeeded | fallback
    output: dict
    provider: str
    model: str
    template_version: str
    attempts: int
    latency_ms: int
    prompt_sha256: str
    errors: list[str] = field(default_factory=list)


def run(task: str, payload: dict, allowed_codes: set[str], provider: Provider) -> GatewayResult:
    """`payload` must already be minimized and masked by the caller."""
    template = prompts.TEMPLATES[task]
    system, user = prompts.system_prompt(task), prompts.user_prompt(payload)
    prompt_hash = hashlib.sha256((system + "\n" + user).encode()).hexdigest()
    errors: list[str] = []
    attempts = 0
    started = time.perf_counter()
    model = getattr(provider, "model", provider.name)

    while attempts < MAX_ATTEMPTS:
        attempts += 1
        try:
            reply = provider.complete(task, system, user, payload, template.schema)
            model = reply.model
            answer = validate(task, reply.text, payload, allowed_codes)
        except AIDisabled as exc:
            errors.append(str(exc))
            break  # switched off: retrying cannot help
        except ProviderError as exc:
            errors.append(f"attempt {attempts}: {exc}")
            continue
        except OutputInvalid as exc:
            errors.append(f"attempt {attempts}: invalid answer: {exc}")
            continue
        return GatewayResult(
            status="succeeded",
            output={**answer, "generated_by": "ai", "ai_generated": True, "label": prompts.AI_LABEL},
            provider=provider.name,
            model=model,
            template_version=template.version,
            attempts=attempts,
            latency_ms=int((time.perf_counter() - started) * 1000),
            prompt_sha256=prompt_hash,
            errors=errors,
        )

    fallback = prompts.render_rule_based(task, payload)
    return GatewayResult(
        status="fallback",
        output={**fallback, "generated_by": "rules_fallback", "ai_generated": False, "label": prompts.FALLBACK_LABEL},
        provider=provider.name,
        model=model,
        template_version=template.version,
        attempts=attempts,
        latency_ms=int((time.perf_counter() - started) * 1000),
        prompt_sha256=prompt_hash,
        errors=errors,
    )
