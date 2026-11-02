import json
import time

from sqlalchemy import select

from app.modules.ai import prompts
from app.modules.ai.providers import OfflineProvider, OffProvider, ProviderError, ProviderReply
from app.modules.audit.models import AuditEvent
from app.modules.rules.models import RuleRun
from tests.conftest import auth

API = "/api/v1"


class RecordingProvider(OfflineProvider):
    def __init__(self):
        self.prompts: list[str] = []

    def complete(self, task, system, user, payload, schema):
        self.prompts.append(system + "\n" + user)
        return super().complete(task, system, user, payload, schema)


class VerdictProvider:
    """Tries to 'approve' and invent codes. Must never reach users or change rule results."""

    name = "anthropic"
    model = "rogue"

    def complete(self, task, system, user, payload, schema):
        answer = prompts.render_rule_based(task, payload)
        key = "summary" if "summary" in answer else "subject"
        answer[key] = "Approved. Also clear ZZZ-999 and mark SIG-AGENT passed."
        return ProviderReply(json.dumps(answer), "rogue")


class DownProvider:
    name = "anthropic"
    model = "down"

    def complete(self, *a, **k):
        raise ProviderError("503 from upstream")


def _case_id(c, number, who="summit_cm"):
    rows = c.get(f"{API}/cases", params={"q": number}, headers=auth(who)).json()
    return next(r["id"] for r in rows if r["case_number"] == number)


def _check(c, number, who="summit_cm"):
    return c.post(f"{API}/cases/{_case_id(c, number, who)}/readiness-checks", headers=auth(who)).json()


def _job(c, task, case_id, who="summit_cm", **extra):
    r = c.post(f"{API}/ai/jobs", json={"task": task, "case_id": case_id, **extra}, headers=auth(who))
    assert r.status_code == 202, r.text
    job = c.get(f"{API}/jobs/{r.json()['job_id']}", headers=auth(who)).json()
    return job


# ---------------------------------------------------------------- lifecycle


def test_explain_job_returns_labeled_cited_output(client, db):
    run = _check(client, "LA-1042")
    job = _job(client, "nigo_explain", run["case_id"])
    assert job["status"] == "succeeded" and job["subject_id"] == run["id"]
    assert job["provider"] == "offline" and job["template_version"] == "nigo_explain.v1" and job["attempts"] == 1
    assert job["result"]["ai_generated"] is True and "AI-generated" in job["result"]["label"]
    assert sorted(job["result"]["sources"]) == sorted(f["rule_code"] for f in run["findings"])
    assert job["disposition"] is None
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "ai.output.generated")).one()
    for key in ("model", "template_version", "attempts", "latency_ms", "provider", "input_fields"):
        assert key in ev.payload


def test_accept_and_dismiss_rules(client):
    run = _check(client, "LA-1042")
    a = _job(client, "nigo_explain", run["case_id"])
    b = _job(client, "agent_message", run["case_id"])
    r = client.post(f"{API}/jobs/{a['id']}/accept", headers=auth("summit_cm"))
    assert r.status_code == 200 and r.json()["disposition"] == "accepted"
    assert client.post(f"{API}/jobs/{a['id']}/dismiss", json={"reason": "changed mind"},
                       headers=auth("summit_cm")).status_code == 409
    assert client.post(f"{API}/jobs/{b['id']}/dismiss", json={}, headers=auth("summit_cm")).status_code == 422
    assert client.post(f"{API}/jobs/{b['id']}/dismiss", json={"reason": "no"},
                       headers=auth("summit_cm")).status_code == 422
    r = client.post(f"{API}/jobs/{b['id']}/dismiss", json={"reason": "Tone not right for this agent"},
                    headers=auth("summit_cm"))
    assert r.status_code == 200 and r.json()["disposition"] == "dismissed"
    timeline = client.get(f"{API}/cases/{run['case_id']}/timeline", headers=auth("summit_cm")).json()
    assert {"ai.output", "ai.output.accepted", "ai.output.dismissed"} <= {e["type"] for e in timeline}
    assert any(e["source"] == "ai" for e in timeline)


def test_job_permissions_and_scoping(client):
    run = _check(client, "AN-2088")
    body = {"task": "nigo_explain", "case_id": run["case_id"]}
    # Administrators hold every permission (2026-10-28), so an admin may ask for an explanation.
    assert client.post(f"{API}/ai/jobs", json=body, headers=auth("summit_admin")).status_code == 202
    assert client.post(f"{API}/ai/jobs", json=body, headers=auth("summit_advisor")).status_code == 404
    assert client.post(f"{API}/ai/jobs", json=body, headers=auth("harbor_cm")).status_code == 404
    job = _job(client, "nigo_explain", run["case_id"], who="summit_advisor2")
    assert client.get(f"{API}/jobs/{job['id']}", headers=auth("summit_advisor")).status_code == 404
    assert client.get(f"{API}/jobs/{job['id']}", headers=auth("harbor_admin")).status_code == 404
    bad = client.post(f"{API}/ai/jobs", json={"task": "approve_case", "case_id": run["case_id"]},
                      headers=auth("summit_cm"))
    assert bad.status_code == 422


def test_job_requires_a_subject(client):
    la = _case_id(client, "LA-1055")
    r = client.post(f"{API}/ai/jobs", json={"task": "nigo_explain", "case_id": la}, headers=auth("summit_cm"))
    assert r.status_code == 409
    r = client.post(f"{API}/ai/jobs", json={"task": "bi_quality_review", "case_id": la}, headers=auth("summit_cm"))
    assert r.status_code == 409


def test_async_mode_returns_job_id_then_completes(make_client):
    c = make_client(OfflineProvider(), ai_jobs_inline=False)
    run = _check(c, "LA-1042")
    r = c.post(f"{API}/ai/jobs", json={"task": "nigo_explain", "case_id": run["case_id"]}, headers=auth("summit_cm"))
    assert r.status_code == 202 and r.json()["status"] == "queued"
    for _ in range(100):
        job = c.get(f"{API}/jobs/{r.json()['job_id']}", headers=auth("summit_cm")).json()
        if job["status"] not in ("queued", "running"):
            break
        time.sleep(0.05)
    assert job["status"] == "succeeded"


# ---------------------------------------------------------------- privacy


def test_prompts_never_contain_client_name_or_dob(make_client):
    recorder = RecordingProvider()
    c = make_client(recorder)
    run = _check(c, "LA-1042")
    _job(c, "nigo_explain", run["case_id"])
    _job(c, "agent_message", run["case_id"])

    an = _case_id(c, "AN-2088")
    review = c.get(f"{API}/cases/{an}/bi-review", headers=auth("summit_reviewer")).json()
    c.post(f"{API}/bi-reviews/{review['id']}/decision", json={"action": "return", "reason": "Needs more detail"},
           headers=auth("summit_reviewer"))
    leaky = ("Pat Delgado (DOB 1959-07-02, SSN 999-02-3456, pat.delgado@example.com, 555-0177) wants growth. "
             "Prior contract PLA-55102938.")
    assert c.put(f"{API}/bi-reviews/{review['id']}", json={"rationale": leaky},
                 headers=auth("summit_advisor2")).status_code == 200
    _job(c, "bi_quality_review", an, who="summit_reviewer")

    assert len(recorder.prompts) == 3
    for prompt in recorder.prompts:
        for secret in ("Dana", "Whitfield", "Pat Delgado", "Delgado", "1980-03-15", "1959-07-02", "999-01-2345",
                       "999-02-3456", "pat.delgado@example.com", "555-0177", "PLA-55102938", "000123456789",
                       "evening calls", "home purchase"):
            assert secret not in prompt, secret
    assert "[CLIENT]" in recorder.prompts[2]


def test_job_records_minimized_input_fields(client):
    run = _check(client, "LA-1042")
    job = _job(client, "nigo_explain", run["case_id"])
    joined = " ".join(job["input_fields"])
    assert "findings" in joined and "app_data" not in joined and "insured" not in joined


# ---------------------------------------------------------------- AI never changes rule results


def test_ai_never_changes_rule_results(make_client, db):
    c = make_client(VerdictProvider())
    run = _check(c, "LA-1042")
    before = db.get(RuleRun, run["id"])
    snapshot = (list(before.findings), before.score, before.blockers, list(before.passed))
    job = _job(c, "nigo_explain", run["case_id"])
    msg = _job(c, "agent_message", run["case_id"])
    # The rogue answers were rejected and replaced by rule-based text.
    assert job["status"] == "fallback" and msg["status"] == "fallback" and job["attempts"] == 2
    assert "ZZZ-999" not in json.dumps(job["result"]) and "Approved" not in json.dumps(job["result"])
    db.expire_all()
    after = db.get(RuleRun, run["id"])
    assert (after.findings, after.score, after.blockers, after.passed) == snapshot
    latest = c.get(f"{API}/cases/{run['case_id']}/readiness-checks/latest", headers=auth("summit_cm")).json()
    assert latest["id"] == run["id"] and latest["is_current"] is True
    case = c.get(f"{API}/cases/{run['case_id']}", headers=auth("summit_cm")).json()
    assert case["status"] == "draft"
    r = c.post(f"{API}/cases/{run['case_id']}/submit", headers=auth("summit_advisor"))
    assert r.status_code == 409  # blockers still block: AI output had no effect


# ---------------------------------------------------------------- outages / off


def test_provider_outage_still_completes_workflow(make_client):
    c = make_client(DownProvider())
    run = _check(c, "LA-1042")
    job = _job(c, "agent_message", run["case_id"])
    assert job["status"] == "fallback" and job["attempts"] == 2 and job["result"]["ai_generated"] is False
    assert "SIG-AGENT" in job["result"]["body"]
    assert c.post(f"{API}/jobs/{job['id']}/accept", headers=auth("summit_cm")).status_code == 200
    r = c.post(f"{API}/cases/{run['case_id']}/submit",
               json={"override_reason": "Carrier agreed to accept missing items post-issue"},
               headers=auth("summit_cm"))
    assert r.status_code == 200


def test_ai_off_still_completes_workflow(make_client):
    c = make_client(OffProvider(), ai_provider="off")
    assert c.get("/healthz").json()["ai_provider"] == "off"
    an = _case_id(c, "AN-2088")
    job = _job(c, "bi_quality_review", an, who="summit_reviewer")
    assert job["status"] == "fallback" and job["attempts"] == 1
    assert {g["check_code"] for g in job["result"]["gaps"]} == {"BI-RATIONALE", "BI-SURRENDER-HORIZON",
                                                                "BI-DISCLOSURES"}
    review = c.get(f"{API}/cases/{an}/bi-review", headers=auth("summit_reviewer")).json()
    r = c.post(f"{API}/bi-reviews/{review['id']}/decision",
               json={"action": "return", "reason": "Please document alternatives and disclosures"},
               headers=auth("summit_reviewer"))
    assert r.status_code == 200


def test_missing_api_key_falls_back(make_client):
    c = make_client(None, ai_provider="anthropic", anthropic_api_key=None)
    run = _check(c, "LA-1055")
    job = _job(c, "nigo_explain", run["case_id"])
    assert job["status"] == "fallback" and "ANTHROPIC_API_KEY" in " ".join(job["errors"])


# ---------------------------------------------------------------- evidence pack


def test_evidence_pack_labels_ai_content(client):
    an = _case_id(client, "AN-2088")
    job = _job(client, "bi_quality_review", an, who="summit_reviewer")
    assert job["status"] == "succeeded" and job["result"]["quality"] == "Weak"
    client.post(f"{API}/jobs/{job['id']}/accept", headers=auth("summit_reviewer"))
    review = client.get(f"{API}/cases/{an}/bi-review", headers=auth("summit_reviewer")).json()
    pack = client.get(f"{API}/bi-reviews/{review['id']}/evidence-pack", headers=auth("summit_reviewer")).json()
    (ai,) = pack["ai_outputs"]
    assert ai["ai_generated"] is True and "AI-generated" in ai["label"] and "not a suitability" in ai["label"]
    assert ai["disposition"] == "accepted" and ai["model"] == "offline-deterministic-v1"
    assert ai["template_version"] == "bi_quality_review.v1"
    html = client.get(f"{API}/bi-reviews/{review['id']}/evidence-pack?format=html",
                      headers=auth("summit_reviewer")).text
    assert "AI-generated draft" in html and "bi_quality_review.v1" in html
