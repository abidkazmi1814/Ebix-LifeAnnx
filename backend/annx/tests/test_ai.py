"""Increment 9: AI assistance — the NIGO explanation and the suitability documentation review, with their test set
(LA-AI-01, -02, -06…12; US-06, US-09; BR-AI-01…09; AC-AI-01, -02, -06, -09).

No test calls a real model: the offline provider is the default and fake providers stand in for a model's answers.
"""

import json

import pytest
from fastapi.testclient import TestClient

from annx.ai import gateway, prompts
from annx.ai.gateway import OffProvider
from annx.config import AnnxSettings
from annx.main import create_app
from annx.tests.conftest import auth
from annx.tests.test_validation import _complete, _validate
from app.modules.ai.providers import ProviderError, ProviderReply
from app.modules.audit import service as audit

API = "/api/annx/v1"


def _sob(client, who="rep"):
    return {r["owner_name"]: r for r in client.get(f"{API}/transactions", headers=auth(who)).json()}


def _henry(client):
    return _sob(client)["Henry Osei"]["id"]  # seeded: validated, failed with field-level errors


def _ask(client, tx_id, task="nigo-explanation", who="rep"):
    r = client.post(f"{API}/transactions/{tx_id}/ai/{task}", headers=auth(who))
    assert r.status_code == 202, r.text
    assert r.json()["status"] == "queued"  # LA-AI-07: the client polls
    return client.get(f"{API}/ai-outputs/{r.json()['id']}", headers=auth(who)).json()


class Recording:
    """A fake model: records what it was sent and replies with the given texts in turn."""

    name, model = "fake", "fake-model"

    def __init__(self, *replies: str | Exception) -> None:
        self.replies, self.payloads = list(replies), []

    def complete(self, task, system, user, payload, schema):  # noqa: ANN001, ANN201
        self.payloads.append(payload)
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(reply, Exception):
            raise reply
        return ProviderReply(reply, self.model)


# ---------------------------------------------------------------- NIGO explanation (US-06, AC-AI-01)


def test_nigo_explanation_covers_every_result(client):
    tx_id = _henry(client)
    run_before = client.get(f"{API}/transactions/{tx_id}/validation", headers=auth("rep")).json()["latest"]
    out = _ask(client, tx_id)
    assert out["status"] == "succeeded" and out["provider"] == "offline" and out["ai_generated"]
    assert out["label"] == prompts.AI_LABEL and out["prompt_version"] == "nigo_explanation.v1"  # LA-AI-12
    codes = [r["code"] for r in run_before["errors"] + run_before["warnings"]]
    assert [i["code"] for i in out["output"]["items"]] == codes  # one fix per result, in order
    assert {i["owner"] for i in out["output"]["items"]} <= set(prompts.OWNERS)
    assert out["output"]["sources"] == codes
    assert "[CLIENT]" in out["output"]["client_note"] and "Osei" not in json.dumps(out["output"])
    run_after = client.get(f"{API}/transactions/{tx_id}/validation", headers=auth("rep")).json()["latest"]
    assert run_after == run_before  # BR-AI-05: AI never changes the results


def test_only_minimum_masked_data_is_sent(client):
    """LA-AI-08 / BR-AI-07."""
    fake = Recording("not json")
    client.app.state.ai_provider = fake
    tx_id = _sob(client)["Maria Delgado"]["id"]
    _ask_after_warning(client, tx_id)
    sent = json.dumps(fake.payloads[0])
    for secret in ("Maria", "Delgado", "1958-04-12", "0417", "maria.delgado@example.com", "Luis", "Northwind"):
        assert secret not in sent
    assert set(fake.payloads[0]) == {"product_type", "transaction_type", "results"}


def _ask_after_warning(client, tx_id):
    """Give Maria's passing application a warning so there is something to explain."""
    client.patch(f"{API}/transactions/{tx_id}", json={"section": "questions", "value": {"answers": {
        "RISK_TOLERANCE": "moderate", "TIME_HORIZON": "under_3", "LIQUID_SHARE": "25_to_50", "IS_REPLACEMENT": "no"}}},
        headers=auth("rep"))
    _validate(client, tx_id)
    return _ask(client, tx_id)


def test_nothing_to_explain(client):
    r = client.post(f"{API}/transactions/{_complete(client)}/ai/nigo-explanation", headers=auth("rep"))
    assert r.status_code == 409 and "validate the application first" in r.json()["error"]["message"]
    tx_id = _complete(client)
    _validate(client, tx_id)  # passes with no warnings
    assert client.post(f"{API}/transactions/{tx_id}/ai/nigo-explanation", headers=auth("rep")).status_code == 409


# ---------------------------------------------------------------- answer checks, fallback (LA-AI-09, test set LA-AI-11)


def _good_answer(results: list[dict]) -> str:
    return json.dumps({"summary": "Fix the items below.",
                       "items": [{"code": r["code"], "explanation": "Needed by the carrier.", "fix": "Enter it.",
                                  "owner": "rep"} for r in results],
                       "client_note": "Dear [CLIENT], please send the items.",
                       "sources": [r["code"] for r in results]})


TEST_SET = [  # a hostile or broken model answer → rule-based fallback (AC-AI-09)
    ("not json", "answer is not valid JSON"),
    ('{"summary": "x"}', "missing field items"),
    ("INVENTED", "mentions unknown codes ['PROD-MADE-UP']"),
    ("VERDICT", "uses verdict language"),
    ("PARTIAL", "does not cover"),
    ("BAD_OWNER", "must be one of"),
]


@pytest.mark.parametrize(("kind", "error"), TEST_SET)
def test_invalid_answers_fall_back_to_rule_based_text(client, kind, error):
    tx_id = _henry(client)
    run = client.get(f"{API}/transactions/{tx_id}/validation", headers=auth("rep")).json()["latest"]
    results = run["errors"] + run["warnings"]
    good = json.loads(_good_answer(results))
    if kind == "INVENTED":
        good["items"][0]["explanation"] = "See rule PROD-MADE-UP."
    elif kind == "VERDICT":
        good["summary"] = "This annuity is suitable for the client."
    elif kind == "PARTIAL":
        good["items"] = good["items"][1:]
    elif kind == "BAD_OWNER":
        good["items"][0]["owner"] = "nobody"
    reply = kind if kind == "not json" or kind.startswith("{") else json.dumps(good)
    client.app.state.ai_provider = Recording(reply)
    out = _ask(client, tx_id)
    assert out["status"] == "fallback" and not out["ai_generated"] and out["label"] == prompts.FALLBACK_LABEL
    assert out["attempts"] == 2 and any(error in e for e in out["errors"])  # retried once, then fell back
    assert [i["code"] for i in out["output"]["items"]] == [r["code"] for r in results]  # fallback is complete


def test_valid_model_answer_is_used(client):
    tx_id = _henry(client)
    run = client.get(f"{API}/transactions/{tx_id}/validation", headers=auth("rep")).json()["latest"]
    client.app.state.ai_provider = Recording(ProviderError("timeout"), _good_answer(run["errors"] + run["warnings"]))
    out = _ask(client, tx_id)
    assert out["status"] == "succeeded" and out["attempts"] == 2 and out["model"] == "fake-model"
    assert out["output"]["client_note"] == "Dear [CLIENT], please send the items."


def test_ai_switched_off_workflow_still_runs(settings, database, seed):
    """LA-AI-10 / BR-AI-06: with AI off, the request still answers with rule-based text and the case can be
    validated and submitted."""
    off = AnnxSettings(env="test", database_url=settings.database_url, outbox_dir=settings.outbox_dir,
                       ai_provider="off")
    with TestClient(create_app(off, database)) as client:
        assert isinstance(client.app.state.ai_provider, OffProvider)
        out = _ask(client, _henry(client))
        assert out["status"] == "fallback" and out["attempts"] == 1 and "switched off" in out["errors"][0]
        maria = _sob(client)["Maria Delgado"]["id"]
        assert client.post(f"{API}/transactions/{maria}/submit", headers=auth("rep")).status_code == 200


# ---------------------------------------------------------------- documentation review (US-09, AC-AI-02)


def test_documentation_review_for_a_case_at_review(client):
    evelyn = _sob(client)["Evelyn Park"]["id"]
    out = _ask(client, evelyn, "suitability-review", "reviewer")
    assert out["status"] == "succeeded" and out["prompt_version"] == "documentation_review.v1"
    o = out["output"]
    assert o["quality"] in prompts.QUALITY
    assert {g["code"] for g in o["gaps"]} == {"DOC-AUTOFAIL", "DOC-WARNING-ANSWERS"}
    assert len(o["reviewer_questions"]) == 2
    text = json.dumps(o).lower()
    assert "suitable" not in text and "approve" not in text and "evelyn" not in text  # BR-AI-09, masking
    assert "bayside" not in text and "into this annuity" in text  # insurer masked as a phrase, words kept
    listed = client.get(f"{API}/transactions/{evelyn}/ai-outputs", headers=auth("reviewer")).json()
    assert listed[0]["id"] == out["id"]  # stored with the case


def test_documentation_review_checks(client):
    evelyn = _sob(client)["Evelyn Park"]["id"]
    r = client.post(f"{API}/transactions/{evelyn}/ai/suitability-review", headers=auth("rep"))
    assert r.status_code == 403  # the reviewer asks for it
    henry = _henry(client)
    r = client.post(f"{API}/transactions/{henry}/ai/suitability-review", headers=auth("reviewer"))
    assert r.status_code == 409


def test_review_verdict_answer_rejected(client):
    evelyn = _sob(client)["Evelyn Park"]["id"]
    verdict = json.dumps({"quality": "Strong", "summary": "The product is suitable for the client.",
                          "gaps": [{"code": "DOC-AUTOFAIL", "description": "x"},
                                   {"code": "DOC-WARNING-ANSWERS", "description": "y"}],
                          "reviewer_questions": [], "sources": ["DOC-AUTOFAIL"]})
    client.app.state.ai_provider = Recording(verdict)
    out = _ask(client, evelyn, "suitability-review", "reviewer")
    assert out["status"] == "fallback" and any("verdict language" in e for e in out["errors"])


# ---------------------------------------------------------------- accept / dismiss (LA-AI-06)


def test_accept_and_dismiss(client, db, seed):
    tx_id = _henry(client)
    first, second = _ask(client, tx_id), _ask(client, tx_id)
    act = f"{API}/ai-outputs/{first['id']}/actions"
    assert client.post(act, json={"action": "accept"}, headers=auth("ops")).status_code == 403
    r = client.post(act, json={"action": "accept"}, headers=auth("rep"))
    assert r.status_code == 200 and r.json()["disposition"] == "accepted"
    assert r.json()["disposed_by_name"] == "Alex Rivera"
    assert client.post(act, json={"action": "dismiss", "reason": "late"}, headers=auth("rep")).status_code == 409
    act2 = f"{API}/ai-outputs/{second['id']}/actions"
    assert client.post(act2, json={"action": "dismiss"}, headers=auth("rep")).status_code == 422  # reason needed
    r = client.post(act2, json={"action": "dismiss", "reason": "Not needed"}, headers=auth("rep"))
    assert r.json()["disposition"] == "dismissed" and r.json()["disposition_reason"] == "Not needed"
    kinds = [e["kind"] for e in client.get(f"{API}/transactions/{tx_id}/timeline", headers=auth("rep")).json()]
    assert kinds[-6:] == ["ai_requested", "ai_output", "ai_requested", "ai_output", "ai_accepted", "ai_dismissed"]
    assert audit.verify_chain(db, seed.tenants["annx-summit"].id).ok


def test_permissions_and_scope(client):
    tx_id = _henry(client)
    assert client.post(f"{API}/transactions/{tx_id}/ai/nigo-explanation", headers=auth("ops")).status_code == 403
    assert client.post(f"{API}/transactions/{tx_id}/ai/nigo-explanation", headers=auth("rep2")).status_code == 404
    out = _ask(client, tx_id)
    assert client.get(f"{API}/ai-outputs/{out['id']}", headers=auth("harbor_rep")).status_code == 404


def test_gateway_code_pattern_accepts_annx_codes():
    assert gateway.CODE_RE.findall("SUIT-TIME_HORIZON-WARN and APP-REQ-PARTIES-OWNER-TAX_ID_LAST4") == [
        "SUIT-TIME_HORIZON-WARN", "APP-REQ-PARTIES-OWNER-TAX_ID_LAST4"]
