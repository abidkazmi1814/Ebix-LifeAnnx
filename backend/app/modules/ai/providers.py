"""Model providers behind the gateway: anthropic | offline | off.

Every provider receives only the already-masked payload and returns raw text. Validation, retry and
fallback live in gateway.py, so a provider can never bypass them.
"""

import json
from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings
from app.modules.ai import prompts


class ProviderError(RuntimeError):
    """Outage, timeout, refusal or any other failure to get an answer."""


class AIDisabled(ProviderError):
    pass


@dataclass(frozen=True)
class ProviderReply:
    text: str
    model: str


class Provider(Protocol):
    name: str

    def complete(self, task: str, system: str, user: str, payload: dict, schema: dict) -> ProviderReply: ...


class OfflineProvider:
    """Deterministic, no network. Builds the answer from the masked rule results (demos, CI, air-gapped)."""

    name = "offline"
    model = "offline-deterministic-v1"

    def complete(self, task: str, system: str, user: str, payload: dict, schema: dict) -> ProviderReply:
        return ProviderReply(json.dumps(prompts.render_rule_based(task, payload)), self.model)


class OffProvider:
    name = "off"

    def complete(self, task: str, system: str, user: str, payload: dict, schema: dict) -> ProviderReply:
        raise AIDisabled("AI is switched off (LIFEANNX_AI_PROVIDER=off)")


class AnthropicProvider:
    """Claude via the Anthropic Messages API with JSON-schema structured output."""

    name = "anthropic"

    def __init__(self, settings: Settings) -> None:
        import anthropic  # imported lazily so the offline/off modes never need the SDK configured

        if not settings.anthropic_api_key:
            raise ProviderError("ANTHROPIC_API_KEY is not set")
        self._anthropic = anthropic
        # The gateway retries once itself, so the SDK does not retry on top of that.
        self._client = anthropic.Anthropic(
            api_key=settings.anthropic_api_key, timeout=settings.ai_timeout_seconds, max_retries=0
        )
        self.model = settings.anthropic_model
        self.max_tokens = settings.ai_max_tokens
        self.effort = settings.ai_effort

    def complete(self, task: str, system: str, user: str, payload: dict, schema: dict) -> ProviderReply:
        a = self._anthropic
        try:
            response = self._client.beta.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                system=system,
                messages=[{"role": "user", "content": user}],
                output_config={"effort": self.effort, "format": {"type": "json_schema", "schema": schema}},
                # If a safety classifier declines, the API re-runs the request on Anthropic's recommended
                # fallback model instead of returning a refusal.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except a.APITimeoutError as exc:
            raise ProviderError("model request timed out") from exc
        except a.RateLimitError as exc:
            raise ProviderError("model rate limited") from exc
        except a.APIStatusError as exc:
            raise ProviderError(f"model API error {exc.status_code}") from exc
        except a.APIConnectionError as exc:
            raise ProviderError("could not reach the model API") from exc

        if response.stop_reason == "refusal":
            raise ProviderError("model declined the request")
        if response.stop_reason == "max_tokens":
            raise ProviderError("model answer was cut off (max_tokens)")
        text = next((b.text for b in response.content if b.type == "text"), "")
        return ProviderReply(text, response.model)


def build_provider(settings: Settings) -> Provider:
    if settings.ai_provider == "anthropic":
        return AnthropicProvider(settings)
    if settings.ai_provider == "off":
        return OffProvider()
    return OfflineProvider()
