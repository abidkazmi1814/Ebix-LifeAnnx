import json

import pytest

from app.modules.ai import gateway, prompts
from app.modules.ai.masking import mask, mask_text
from app.modules.ai.providers import OfflineProvider, OffProvider, ProviderError, ProviderReply
from app.modules.ai.validator import OutputInvalid, validate

NIGO_CTX = {
    "case_number": "LA-1042",
    "product_type": "term_life",
    "score": 64,
    "findings": [
        {"rule_code": "SIG-AGENT", "rule_version": 1, "severity": "blocker", "field": "signatures.agent",
         "message": "Agent signature is missing.", "fix": "Have the agent sign.", "owner": "advisor"},
        {"rule_code": "PROD-APPT", "rule_version": 1, "severity": "blocker", "field": "producer.appointed",
         "message": "Producer is not appointed.", "fix": "Request the appointment.", "owner": "case_manager"},
    ],
}
BI_CTX = {
    "case_number": "AN-2088",
    "check_results": [
        {"code": "BI-RATIONALE", "severity": "blocker", "passed": False, "message": "Rationale has 6 words."},
        {"code": "BI-LIQUIDITY", "severity": "blocker", "passed": True, "message": "Liquidity preserved."},
    ],
}
ALLOWED = {"SIG-AGENT", "PROD-APPT", "HIPAA-AUTH", "BI-RATIONALE", "BI-LIQUIDITY"}


# ---------------------------------------------------------------- masking


def test_mask_text_scrubs_personal_data():
    text = ("Dana Whitfield (SSN 999-01-2345, dob 1980-03-15 or 3/15/1980) at dana.w@example.com, "
            "555-0142 or (614) 555-0199, account 000123456789, prior contract PLA-55102938. Dana called.")
    masked = mask_text(text, ["Dana Whitfield"])
    for secret in ("Dana", "Whitfield", "999-01-2345", "1980-03-15", "3/15/1980", "dana.w@example.com",
                   "555-0142", "555-0199", "000123456789", "PLA-55102938"):
        assert secret not in masked, secret
    assert "[CLIENT]" in masked and "[SSN]" in masked and "[EMAIL]" in masked and "[DATE]" in masked


def test_mask_redacts_sensitive_keys_recursively():
    data = {"insured": {"name": "Dana", "dob": "1980-03-15", "ssn": "x", "state": "OH", "stated_age": 44},
            "notes": "call evenings", "beneficiaries": [{"name": "Chris", "share_pct": 60}],
            "payment": {"account_number": "000123456789", "method": "eft"}}
    masked = mask(data)
    assert masked["insured"] == {"name": "[REDACTED]", "dob": "[REDACTED]", "ssn": "[REDACTED]", "state": "OH",
                                 "stated_age": 44}
    assert masked["notes"] == "[REDACTED]"
    assert masked["beneficiaries"][0] == {"name": "[REDACTED]", "share_pct": 60}
    assert masked["payment"] == {"account_number": "[REDACTED]", "method": "eft"}


def test_mask_leaves_rule_codes_and_case_numbers():
    assert mask_text("SIG-AGENT on LA-1042 and BI-RATIONALE") == "SIG-AGENT on LA-1042 and BI-RATIONALE"


# ---------------------------------------------------------------- validator


@pytest.mark.parametrize("task,ctx", [("nigo_explain", NIGO_CTX), ("agent_message", NIGO_CTX),
                                      ("bi_quality_review", BI_CTX)])
def test_rule_based_output_passes_validation(task, ctx):
    answer = validate(task, json.dumps(prompts.render_rule_based(task, ctx)), ctx, ALLOWED)
    assert answer["sources"]


def _nigo(**overrides):
    base = prompts.render_rule_based("nigo_explain", NIGO_CTX)
    base.update(overrides)
    return json.dumps(base)


def test_validator_rejects_invented_codes():
    raw = _nigo(summary="Also check rule FAKE-123 before sending.")
    with pytest.raises(OutputInvalid, match="unknown codes"):
        validate("nigo_explain", raw, NIGO_CTX, ALLOWED)
    raw = _nigo(sources=["SIG-AGENT", "PROD-APPT", "MADE-UP"])
    with pytest.raises(OutputInvalid, match="unknown"):
        validate("nigo_explain", raw, NIGO_CTX, ALLOWED)


def test_validator_rejects_missing_coverage():
    base = prompts.render_rule_based("nigo_explain", NIGO_CTX)
    base["findings"] = base["findings"][:1]
    with pytest.raises(OutputInvalid, match=r"does not cover \['PROD-APPT'\]"):
        validate("nigo_explain", json.dumps(base), NIGO_CTX, ALLOWED)
    msg = prompts.render_rule_based("agent_message", NIGO_CTX)
    msg["body"] = msg["body"].replace("PROD-APPT", "")
    with pytest.raises(OutputInvalid, match="body does not mention"):
        validate("agent_message", json.dumps(msg), NIGO_CTX, ALLOWED)
    bi = prompts.render_rule_based("bi_quality_review", BI_CTX)
    bi["gaps"] = []
    with pytest.raises(OutputInvalid, match="does not cover"):
        validate("bi_quality_review", json.dumps(bi), BI_CTX, ALLOWED)


@pytest.mark.parametrize(
    "sentence",
    [
        "This annuity is suitable for the client.",
        "The product appears appropriate given the profile.",
        "The recommendation is in the client's best interest.",
        "The file meets the best-interest standard.",
        "The case can be approved.",
        "The policy will be issued next week.",
        "We recommend approval.",
    ],
)
def test_validator_rejects_verdict_language(sentence):
    bi = prompts.render_rule_based("bi_quality_review", BI_CTX)
    bi["summary"] = sentence
    with pytest.raises(OutputInvalid, match="verdict language"):
        validate("bi_quality_review", json.dumps(bi), BI_CTX, ALLOWED)


def test_validator_rejects_bad_json_and_wrong_shape():
    with pytest.raises(OutputInvalid, match="not valid JSON"):
        validate("nigo_explain", "Sure! Here is the explanation...", NIGO_CTX, ALLOWED)
    with pytest.raises(OutputInvalid, match="missing field"):
        validate("nigo_explain", json.dumps({"summary": "x"}), NIGO_CTX, ALLOWED)
    bi = prompts.render_rule_based("bi_quality_review", BI_CTX)
    bi["quality"] = "Excellent"
    with pytest.raises(OutputInvalid, match="must be one of"):
        validate("bi_quality_review", json.dumps(bi), BI_CTX, ALLOWED)


# ---------------------------------------------------------------- gateway


class ScriptedProvider:
    name = "anthropic"
    model = "scripted"

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = 0

    def complete(self, task, system, user, payload, schema):
        self.calls += 1
        reply = self.replies[min(self.calls - 1, len(self.replies) - 1)]
        if isinstance(reply, Exception):
            raise reply
        return ProviderReply(reply, "claude-test")


def test_bad_provider_retries_once_then_falls_back():
    provider = ScriptedProvider("not json at all")
    result = gateway.run("nigo_explain", NIGO_CTX, ALLOWED, provider)
    assert provider.calls == 2 and result.attempts == 2
    assert result.status == "fallback" and result.output["generated_by"] == "rules_fallback"
    assert result.output["ai_generated"] is False
    assert [f["rule_code"] for f in result.output["findings"]] == ["SIG-AGENT", "PROD-APPT"]
    assert len(result.errors) == 2


def test_invalid_then_valid_answer_succeeds_on_retry():
    good = json.dumps(prompts.render_rule_based("nigo_explain", NIGO_CTX))
    provider = ScriptedProvider(_nigo(summary="Rule NOPE-1 applies."), good)
    result = gateway.run("nigo_explain", NIGO_CTX, ALLOWED, provider)
    assert result.status == "succeeded" and result.attempts == 2 and result.model == "claude-test"
    assert result.output["ai_generated"] is True and result.output["label"] == prompts.AI_LABEL


def test_outage_falls_back():
    provider = ScriptedProvider(ProviderError("connection refused"))
    result = gateway.run("agent_message", NIGO_CTX, ALLOWED, provider)
    assert result.status == "fallback" and result.attempts == 2
    assert "SIG-AGENT" in result.output["body"]


def test_ai_off_falls_back_without_retry():
    result = gateway.run("bi_quality_review", BI_CTX, ALLOWED, OffProvider())
    assert result.status == "fallback" and result.attempts == 1
    assert result.output["gaps"][0]["check_code"] == "BI-RATIONALE"


def test_offline_provider_is_deterministic_and_logs_versions():
    a = gateway.run("nigo_explain", NIGO_CTX, ALLOWED, OfflineProvider())
    b = gateway.run("nigo_explain", NIGO_CTX, ALLOWED, OfflineProvider())
    assert a.output == b.output and a.prompt_sha256 == b.prompt_sha256
    assert a.template_version == "nigo_explain.v1" and a.model == "offline-deterministic-v1" and a.attempts == 1


# ---------------------------------------------------------------- Anthropic provider (SDK stubbed, no network)


class _Block:
    def __init__(self, text):
        self.type, self.text = "text", text


class _Response:
    def __init__(self, text, stop_reason="end_turn"):
        self.content, self.stop_reason, self.model = [_Block(text)], stop_reason, "claude-opus-5-5"


def _anthropic_provider(monkeypatch, response):
    from app.core.config import Settings
    from app.modules.ai.providers import AnthropicProvider

    provider = AnthropicProvider(Settings(ai_provider="anthropic", anthropic_api_key="test-key"))
    calls = []

    def fake_create(**kwargs):
        calls.append(kwargs)
        return response

    monkeypatch.setattr(provider._client.beta.messages, "create", fake_create)
    return provider, calls


def test_anthropic_provider_request_shape(monkeypatch):
    good = json.dumps(prompts.render_rule_based("nigo_explain", NIGO_CTX))
    provider, calls = _anthropic_provider(monkeypatch, _Response(good))
    result = gateway.run("nigo_explain", NIGO_CTX, ALLOWED, provider)
    assert result.status == "succeeded" and result.model == "claude-opus-5-5"
    (kw,) = calls
    assert kw["model"] == "claude-opus-5-5"
    assert kw["output_config"]["format"]["type"] == "json_schema"
    assert kw["output_config"]["format"]["schema"] == prompts.TEMPLATES["nigo_explain"].schema
    assert kw["fallbacks"] == "default" and kw["betas"] == ["server-side-fallback-2026-07-01"]
    assert "temperature" not in kw and "thinking" not in kw
    assert "Never say a product is suitable" in kw["system"]


def test_anthropic_refusal_falls_back(monkeypatch):
    provider, calls = _anthropic_provider(monkeypatch, _Response("", stop_reason="refusal"))
    result = gateway.run("nigo_explain", NIGO_CTX, ALLOWED, provider)
    assert result.status == "fallback" and len(calls) == 2 and "declined" in result.errors[0]


def test_anthropic_provider_requires_key():
    from app.core.config import Settings
    from app.modules.ai.providers import AnthropicProvider

    with pytest.raises(ProviderError, match="ANTHROPIC_API_KEY"):
        AnthropicProvider(Settings(ai_provider="anthropic", anthropic_api_key=None))
