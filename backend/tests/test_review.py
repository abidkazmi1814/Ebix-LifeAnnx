import copy

import pytest
from sqlalchemy import select

from app.modules.audit.models import AuditEvent
from app.modules.review.checks import run_checks
from app.seed_data import AN_2088_REVIEW
from tests.conftest import auth

API = "/api/v1"
GOOD_RATIONALE = (
    "The client is 67, conservative, and wants to protect principal while keeping some index-linked growth. "
    "The recommended product has a surrender period that fits her seven-year horizon, keeps more than enough "
    "liquid assets for stated needs, and replaces a contract with lower caps without losing living benefits."
)


def _open(spec):
    return {r["code"] for r in run_checks(spec) if not r["passed"]}


# ---------------------------------------------------------------- checks (pure)


def test_seeded_review_has_exactly_three_open_blockers():
    results = run_checks(AN_2088_REVIEW)
    assert {r["code"] for r in results if not r["passed"]} == {"BI-RATIONALE", "BI-SURRENDER-HORIZON",
                                                               "BI-DISCLOSURES"}
    assert all(r["severity"] == "blocker" for r in results if not r["passed"])


def _fixed():
    spec = copy.deepcopy(AN_2088_REVIEW)
    spec["rationale"] = GOOD_RATIONALE
    spec["recommendation"]["surrender_period_years"] = 7
    spec["disclosures"]["producer_relationship_and_compensation"] = True
    return spec


def test_fully_documented_review_passes():
    assert _open(_fixed()) == set()


def test_rationale_needs_forty_words():
    spec = _fixed()
    spec["rationale"] = " ".join(["word"] * 39)
    assert _open(spec) == {"BI-RATIONALE"}
    spec["rationale"] += " forty"
    assert _open(spec) == set()


@pytest.mark.parametrize(
    "mutate,expected",
    [
        (lambda s: s["alternatives"].clear(), {"BI-ALTERNATIVES"}),
        (lambda s: s["alternatives"][0].update(reason_not_selected=""), {"BI-ALTERNATIVES"}),
        (lambda s: s["recommendation"].update(surrender_period_years=None), {"BI-SURRENDER-HORIZON"}),
        (lambda s: s["consumer_profile"].update(liquidity_needs=200000), {"BI-LIQUIDITY"}),
        (lambda s: s["consumer_profile"].update(net_worth=450000), {"BI-CONCENTRATION"}),
        (lambda s: s["replacement"].update(comparison_completed=False), {"BI-REPLACEMENT"}),
        (lambda s: s["replacement"].update(benefits_lost=""), {"BI-REPLACEMENT"}),
        (lambda s: s["replacement"].update(existing_surrender_charge=0), set()),  # 0 is a valid answer
        (lambda s: s.update(replacement={"is_replacement": False}), set()),  # not applicable
        (lambda s: s["consumer_profile"].pop("risk_tolerance"), {"BI-PROFILE"}),
        (lambda s: s["disclosures"].update(buyers_guide=False), {"BI-DISCLOSURES"}),
    ],
)
def test_individual_checks(mutate, expected):
    spec = _fixed()
    mutate(spec)
    assert _open(spec) == expected


def test_concentration_is_only_a_warning():
    spec = _fixed()
    spec["consumer_profile"]["net_worth"] = 450000
    (r,) = [r for r in run_checks(spec) if not r["passed"]]
    assert r["severity"] == "warning"


def test_replacement_check_absent_when_not_replacement():
    spec = _fixed()
    spec["replacement"] = {"is_replacement": False}
    assert "BI-REPLACEMENT" not in {r["code"] for r in run_checks(spec)}


# ---------------------------------------------------------------- API


def _case_id(client, number):
    rows = client.get(f"{API}/cases", params={"q": number}, headers=auth("summit_cm")).json()
    return next(r["id"] for r in rows if r["case_number"] == number)


def _review(client, who="summit_reviewer"):
    r = client.get(f"{API}/cases/{_case_id(client, 'AN-2088')}/bi-review", headers=auth(who))
    assert r.status_code == 200, r.text
    return r.json()


def test_seeded_review_is_submitted_and_scoped(client):
    review = _review(client)
    assert review["status"] == "submitted"
    assert sorted(review["check_results"]["open_blockers"]) == ["BI-DISCLOSURES", "BI-RATIONALE",
                                                                "BI-SURRENDER-HORIZON"]
    assert client.get(f"{API}/bi-reviews/{review['id']}", headers=auth("summit_advisor")).status_code == 404
    assert client.get(f"{API}/bi-reviews/{review['id']}", headers=auth("harbor_reviewer")).status_code == 404
    queue = client.get(f"{API}/bi-reviews", params={"status": "submitted"}, headers=auth("summit_reviewer")).json()
    assert [q["case_number"] for q in queue] == ["AN-2088"] and queue[0]["open_blockers"] == 3


def test_review_only_for_annuities_and_one_open_per_case(client):
    r = client.post(f"{API}/cases/{_case_id(client, 'LA-1042')}/bi-review", headers=auth("summit_cm"))
    assert r.status_code == 422
    r = client.post(f"{API}/cases/{_case_id(client, 'AN-2088')}/bi-review", headers=auth("summit_cm"))
    assert r.status_code == 409


def test_approve_with_open_blockers_requires_override(client, db):
    rid = _review(client)["id"]
    path = f"{API}/bi-reviews/{rid}/decision"
    r = client.post(path, json={"action": "approve"}, headers=auth("summit_reviewer"))
    assert r.status_code == 409 and len(r.json()["error"]["details"]["open_blockers"]) == 3
    r = client.post(path, json={"action": "approve", "override_reason": "ok"}, headers=auth("summit_reviewer"))
    assert r.status_code == 422
    reason = "Compensation disclosure confirmed delivered by phone; signed copy to follow"
    r = client.post(path, json={"action": "approve", "override_reason": reason}, headers=auth("summit_reviewer"))
    assert r.status_code == 200 and r.json()["status"] == "approved" and r.json()["override_reason"] == reason
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "bi_review.approved_with_override")).one()
    assert len(ev.payload["open_blockers"]) == 3 and ev.payload["override_reason"] == reason
    assert client.post(path, json={"action": "close", "reason": "too late now"},
                       headers=auth("summit_reviewer")).status_code == 409


def test_only_reviewers_and_administrators_decide(client):
    rid = _review(client)["id"]
    body = {"action": "return", "reason": "Please expand the rationale"}
    for who in ("summit_advisor2", "summit_cm"):
        assert client.post(f"{API}/bi-reviews/{rid}/decision", json=body, headers=auth(who)).status_code == 403
    # Administrators hold every permission (2026-10-28).
    r = client.post(f"{API}/bi-reviews/{rid}/decision", json=body, headers=auth("summit_admin"))
    assert r.status_code == 200 and r.json()["status"] == "returned"


def test_nobody_decides_a_review_they_submitted_not_even_an_administrator(client, db, seed):
    """Separation of duties survives full administrator access."""
    from app.modules.review.models import BestInterestReview

    rid = _review(client)["id"]
    review = db.get(BestInterestReview, rid)
    review.submitted_by = seed.users["lax_dev_summit_admin"].id  # as if the admin had submitted it
    db.commit()
    r = client.post(f"{API}/bi-reviews/{rid}/decision", json={"action": "return", "reason": "x"},
                    headers=auth("summit_admin"))
    assert r.status_code == 403 and "own review" in r.json()["error"]["message"]


def test_return_fix_resubmit_approve_without_override(client):
    rid = _review(client)["id"]
    path = f"{API}/bi-reviews/{rid}"
    r = client.post(f"{path}/decision", json={"action": "return"}, headers=auth("summit_reviewer"))
    assert r.status_code == 422  # a reason is required to return
    r = client.post(f"{path}/decision", json={"action": "return", "reason": "Rationale and disclosures incomplete"},
                    headers=auth("summit_reviewer"))
    assert r.json()["status"] == "returned"

    fixed = _fixed()
    r = client.put(path, json={"rationale": fixed["rationale"], "recommendation": fixed["recommendation"],
                               "disclosures": fixed["disclosures"]}, headers=auth("summit_advisor2"))
    assert r.status_code == 200, r.text
    check = client.post(f"{path}/check", headers=auth("summit_advisor2")).json()
    assert check["open_blockers"] == [] and check["checks_version"] == "bi-checks-1.0"
    assert client.post(f"{path}/submit", headers=auth("summit_advisor2")).json()["status"] == "submitted"
    assert client.put(path, json={"rationale": "x"}, headers=auth("summit_advisor2")).status_code == 409
    r = client.post(f"{path}/decision", json={"action": "approve", "override_reason": "not needed"},
                    headers=auth("summit_reviewer"))
    assert r.status_code == 200 and r.json()["status"] == "approved" and r.json()["override_reason"] is None


def test_put_validates_sections(client):
    rid = _review(client)["id"]
    client.post(f"{API}/bi-reviews/{rid}/decision", json={"action": "return", "reason": "Needs more detail"},
                headers=auth("summit_reviewer"))
    r = client.put(f"{API}/bi-reviews/{rid}", json={"consumer_profile": {"risk_tolerance": "yolo"}},
                   headers=auth("summit_advisor2"))
    assert r.status_code == 422
    r = client.put(f"{API}/bi-reviews/{rid}", json={"consumer_profile": {"unknown_field": 1}},
                   headers=auth("summit_advisor2"))
    assert r.status_code == 422


def test_evidence_pack_json_and_html(client):
    rid = _review(client)["id"]
    client.post(f"{API}/bi-reviews/{rid}/decision", json={"action": "close", "reason": "Client withdrew the case"},
                headers=auth("summit_reviewer"))
    pack = client.get(f"{API}/bi-reviews/{rid}/evidence-pack", headers=auth("summit_cm")).json()
    assert pack["case"]["case_number"] == "AN-2088"
    assert pack["review"]["status"] == "closed" and pack["review"]["decided_by"] == "Morgan Chen"
    assert pack["documentation"]["rationale"] == AN_2088_REVIEW["rationale"]
    assert pack["completeness_checks"]["checks_version"] == "bi-checks-1.0"
    actions = [h["action"] for h in pack["history"]]
    assert actions[0] == "bi_review.created" and actions[-1] == "bi_review.closed"
    assert all(len(h["hash"]) == 64 for h in pack["history"])
    assert "does not determine suitability" in pack["statement"]

    html = client.get(f"{API}/bi-reviews/{rid}/evidence-pack", params={"format": "html"}, headers=auth("summit_cm"))
    assert html.status_code == 200 and html.headers["content-type"].startswith("text/html")
    assert "Best-interest evidence pack" in html.text and "BI-SURRENDER-HORIZON" in html.text


def test_evidence_html_escapes_user_content(client):
    rid = _review(client)["id"]
    client.post(f"{API}/bi-reviews/{rid}/decision", json={"action": "return", "reason": "Needs more detail"},
                headers=auth("summit_reviewer"))
    client.put(f"{API}/bi-reviews/{rid}", json={"rationale": "<script>alert(1)</script>"},
               headers=auth("summit_advisor2"))
    html = client.get(f"{API}/bi-reviews/{rid}/evidence-pack?format=html", headers=auth("summit_cm")).text
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html
