"""Increment 4: suitability questions, groups and the review stop (LA-QST-05…09; US-17; BR-SUI-01…05; PD-02, PD-03,
PD-20)."""

import pytest

from annx.suitability import engine
from annx.tests.conftest import auth
from app.modules.audit import service as audit

API = "/api/annx/v1"
LOW = {"RISK_TOLERANCE": "aggressive", "TIME_HORIZON": "over_7", "LIQUID_SHARE": "under_25", "IS_REPLACEMENT": "no"}


def _config(client, who="compliance"):
    r = client.get(f"{API}/suitability/config", headers=auth(who))
    assert r.status_code == 200, r.text
    return r.json()


def _ids(client):
    cfg = _config(client)
    groups = {g["code"]: g for g in cfg["groups"]}
    questions = {q["code"]: q for g in cfg["groups"] for q in g["questions"]}
    return groups, questions, cfg["review_stops"]


def _eval(client, answers, facts=None, who="compliance"):
    r = client.post(f"{API}/suitability/evaluate", json={"answers": answers, "facts": facts or {"owner.age": 60}},
                    headers=auth(who))
    assert r.status_code == 200, r.text
    return r.json()


def _opt(code, score=0, flag="none"):
    return {"code": code, "label": code.title(), "score": score, "flag": flag}


# ---------------------------------------------------------------- seeded configuration


def test_seeded_configuration(client):
    groups, questions, stops = _ids(client)
    assert list(groups) == ["PROFILE", "REPLACEMENT"]
    assert groups["PROFILE"]["threshold"] == 5 and groups["REPLACEMENT"]["threshold"] == 2
    assert [q["code"] for q in groups["PROFILE"]["questions"]] == [
        "RISK_TOLERANCE", "TIME_HORIZON", "LIQUID_SHARE", "SENIOR_REVIEW"]
    assert {o["code"]: o["flag"] for o in questions["SURRENDER_CHARGE"]["options"]} == {
        "no": "none", "yes": "auto_fail"}
    assert [(s["code"], s["active"]) for s in stops] == [("SUITABILITY", True)]
    # reps and reviewers can read the questions (the wizard and the review screen need them)
    assert client.get(f"{API}/suitability/config", headers=auth("rep")).status_code == 200
    assert client.get(f"{API}/suitability/config", headers=auth("reviewer")).status_code == 200
    assert client.get(f"{API}/suitability/config", headers=auth("carrier_analyst")).status_code == 403


# ---------------------------------------------------------------- scoring and routing


def test_low_risk_answers_do_not_route(client):
    r = _eval(client, LOW)
    assert r["score"] == 0 and r["review_required"] is False and r["review_stop"] is None
    assert r["errors"] == [] and r["reasons"] == []


def test_threshold_is_exclusive(client):
    """PD-03: 5 is not above a threshold of 5; 7 is."""
    at = _eval(client, {**LOW, "RISK_TOLERANCE": "conservative", "TIME_HORIZON": "3_to_7"})
    assert {g["code"]: g["score"] for g in at["groups"]}["PROFILE"] == 5
    assert at["review_required"] is False
    above = _eval(client, {**LOW, "RISK_TOLERANCE": "conservative", "TIME_HORIZON": "3_to_7",
                           "LIQUID_SHARE": "25_to_50"})
    assert above["score"] == 7 and above["review_required"] is True
    assert above["review_stop"]["name"] == "Principal suitability review"
    assert above["reasons"] == ["Investor profile scored 7, above its threshold of 5"]


def test_auto_fail_forces_review_and_follow_up_question(client):
    """BR-SUI-02 / AC-VAL-05a; display condition on an earlier answer."""
    no = _eval(client, LOW)
    assert "SURRENDER_CHARGE" not in no["shown"]
    missing = _eval(client, {**LOW, "IS_REPLACEMENT": "yes"})
    assert "SURRENDER_CHARGE" in missing["shown"]
    assert [e["question_code"] for e in missing["errors"]] == ["SURRENDER_CHARGE"]
    assert missing["review_required"] is False  # 2 is not above 2
    r = _eval(client, {**LOW, "IS_REPLACEMENT": "yes", "SURRENDER_CHARGE": "yes"})
    assert r["review_required"] is True
    assert [f["question_code"] for f in r["auto_fail"]] == ["SURRENDER_CHARGE"]
    assert r["reasons"][0].startswith("answer 'Yes' to")
    assert "Replacement scored 5, above its threshold of 2" in r["reasons"]


def test_warning_never_routes_by_itself(client):
    """BR-SUI-04."""
    r = _eval(client, {**LOW, "TIME_HORIZON": "under_3"})
    assert [w["answer"] for w in r["warnings"]] == ["Within 3 years"]
    assert r["score"] == 5 and r["review_required"] is False


def test_fact_condition_and_hidden_answers_ignored(client):
    """PD-20: a question shown only for older owners; hidden answers are neither required nor scored."""
    young = _eval(client, {**LOW, "SENIOR_REVIEW": "no"}, {"owner.age": 60})
    assert "SENIOR_REVIEW" not in young["shown"] and young["warnings"] == [] and young["score"] == 0
    old = _eval(client, LOW, {"owner.age": 80})
    assert [e["question_code"] for e in old["errors"]] == ["SENIOR_REVIEW"]
    old = _eval(client, {**LOW, "SENIOR_REVIEW": "no"}, {"owner": {"age": 80}})
    assert old["score"] == 2 and [w["question_code"] for w in old["warnings"]] == ["SENIOR_REVIEW"]


def test_unknown_answer_and_two_answers_to_single_choice(client):
    r = _eval(client, {**LOW, "RISK_TOLERANCE": "reckless", "TIME_HORIZON": ["over_7", "under_3"]})
    assert [(e["question_code"], e["message"]) for e in r["errors"]] == [
        ("RISK_TOLERANCE", "unknown answer reckless"), ("RISK_TOLERANCE", "answer required: "
                                                        "What is the client's risk tolerance?"),
        ("TIME_HORIZON", "choose one answer")]


def test_evaluate_permissions(client):
    assert client.post(f"{API}/suitability/evaluate", json={"answers": LOW}, headers=auth("rep")).status_code == 200
    assert client.post(f"{API}/suitability/evaluate", json={"answers": LOW},
                       headers=auth("product_admin")).status_code == 403


# ---------------------------------------------------------------- configuration changes and history


def test_create_question_with_multi_choice_and_history(client):
    groups, _, _ = _ids(client)
    r = client.post(f"{API}/questions", headers=auth("compliance"), json={
        "group_id": groups["PROFILE"]["id"], "code": "OBJECTIVES", "text": "What are the client's objectives?",
        "kind": "multi_choice", "options": [_opt("income", 0), _opt("growth", 1), _opt("speculation", 4, "auto_fail")],
        "note": "added after audit"})
    assert r.status_code == 201, r.text
    qid = r.json()["id"]
    res = _eval(client, {**LOW, "OBJECTIVES": ["income", "growth"]})
    assert res["score"] == 1 and res["review_required"] is False
    assert _eval(client, {**LOW, "OBJECTIVES": ["speculation"]})["review_required"] is True

    r = client.patch(f"{API}/questions/{qid}", headers=auth("compliance"),
                     json={"text": "What are the client's investment objectives?", "note": "wording"})
    assert r.json()["version"] == 2
    r = client.patch(f"{API}/questions/{qid}", headers=auth("compliance"), json={"active": False})
    assert r.json()["active"] is False and r.json()["version"] == 3
    hist = client.get(f"{API}/suitability/history", params={"entity_id": qid}, headers=auth("compliance")).json()
    assert [(h["version"], h["action"]) for h in hist] == [(3, "retired"), (2, "changed"), (1, "created")]
    assert hist[1]["snapshot"]["text"] == "What are the client's investment objectives?"
    assert hist[2]["snapshot"]["text"] == "What are the client's objectives?"
    assert hist[2]["note"] == "added after audit" and hist[0]["changed_by_name"] == "Casey Nguyen"
    # a retired question is no longer asked or scored
    assert "OBJECTIVES" not in _eval(client, {**LOW, "OBJECTIVES": ["speculation"]})["shown"]


def test_threshold_change_and_group_retirement(client):
    groups, _, _ = _ids(client)
    gid = groups["PROFILE"]["id"]
    answers = {**LOW, "RISK_TOLERANCE": "conservative"}
    assert _eval(client, answers)["review_required"] is False
    assert client.patch(f"{API}/question-groups/{gid}", json={"threshold": 2},
                        headers=auth("compliance")).json()["version"] == 2
    assert _eval(client, answers)["review_required"] is True
    assert client.patch(f"{API}/question-groups/{gid}", json={"clear_threshold": True},
                        headers=auth("compliance")).json()["threshold"] is None
    assert _eval(client, answers)["review_required"] is False  # no threshold → never routes by score
    assert client.patch(f"{API}/question-groups/{gid}", json={"active": False},
                        headers=auth("compliance")).json()["active"] is False
    assert "RISK_TOLERANCE" not in _eval(client, answers)["shown"]
    assert client.patch(f"{API}/question-groups/{gid}", json={"active": False},
                        headers=auth("compliance")).status_code == 409  # nothing changed


@pytest.mark.parametrize(("body", "message"), [
    ({"code": "x"}, "codes start with a letter"),
    ({"code": "RISK_TOLERANCE"}, "already exists"),
    ({"options": [_opt("only")]}, "at least 2 answer options"),
    ({"options": [_opt("a"), _opt("a")]}, "used twice"),
    ({"options": [_opt("a"), _opt("b", flag="block")]}, "unknown flag"),
    ({"options": [_opt("a"), _opt("b", score=-1)]}, "whole number"),
    ({"display_condition": {"regex": ["a", "b"]}}, "invalid condition"),
    ({"display_condition": {"==": [{"var": "owner.shoe_size"}, 1]}}, "invalid condition"),
    ({"display_condition": {"==": [{"var": "answers.SURRENDER_CHARGE"}, "yes"]}}, "invalid condition"),
])
def test_question_checks(client, body, message):
    groups, _, _ = _ids(client)
    payload = {"group_id": groups["PROFILE"]["id"], "code": "NEW_Q", "text": "A new question?",
               "options": [_opt("a"), _opt("b")], **body}
    r = client.post(f"{API}/questions", json=payload, headers=auth("compliance"))
    assert r.status_code in (409, 422), r.text
    assert message in r.json()["error"]["message"]


def test_condition_errors_name_the_problem(client):
    groups, _, _ = _ids(client)
    r = client.post(f"{API}/questions", headers=auth("compliance"), json={
        "group_id": groups["PROFILE"]["id"], "code": "NEW_Q", "text": "A new question?",
        "options": [_opt("a"), _opt("b")],
        "display_condition": {"==": [{"var": "answers.SURRENDER_CHARGE"}, "yes"]}})
    errors = r.json()["error"]["details"]["errors"]
    assert errors == [{"field": "condition", "message":
                       "display condition: 'answers.SURRENDER_CHARGE' must refer to a question asked before this one"}]


def test_cannot_retire_a_question_others_depend_on(client):
    _, questions, _ = _ids(client)
    r = client.patch(f"{API}/questions/{questions['IS_REPLACEMENT']['id']}", json={"active": False},
                     headers=auth("compliance"))
    assert r.status_code == 409 and "SURRENDER_CHARGE" in r.json()["error"]["message"]


def test_one_active_review_stop(client):
    """LA-REV-07: one stop in the MVP."""
    _, _, stops = _ids(client)
    r = client.post(f"{API}/review-stops", json={"code": "SECOND", "name": "Second stop"}, headers=auth("compliance"))
    assert r.status_code == 409 and "one review stop" in r.json()["error"]["message"]
    sid = stops[0]["id"]
    r = client.patch(f"{API}/review-stops/{sid}", json={"active": False}, headers=auth("compliance"))
    assert r.status_code == 200
    routed = _eval(client, {**LOW, "IS_REPLACEMENT": "yes", "SURRENDER_CHARGE": "yes"})
    assert routed["review_required"] is True and routed["review_stop"] is None
    assert routed["reasons"][-1] == "no active review stop is configured"
    r = client.post(f"{API}/review-stops", json={"code": "SECOND", "name": "Second stop"}, headers=auth("compliance"))
    assert r.status_code == 201
    assert client.patch(f"{API}/review-stops/{sid}", json={"active": True},
                        headers=auth("compliance")).status_code == 409


def test_permissions_and_isolation(client):
    groups, _, _ = _ids(client)
    body = {"code": "NEW_G", "name": "New group"}
    assert client.post(f"{API}/question-groups", json=body, headers=auth("rep")).status_code == 403
    assert client.post(f"{API}/question-groups", json=body, headers=auth("product_admin")).status_code == 403
    assert client.post(f"{API}/question-groups", json=body, headers=auth("compliance")).status_code == 201
    assert client.post(f"{API}/question-groups", json=body, headers=auth("harbor_admin")).status_code == 201
    harbor = client.get(f"{API}/suitability/config", headers=auth("harbor_admin")).json()
    assert [g["code"] for g in harbor["groups"]] == ["NEW_G"]
    assert client.patch(f"{API}/question-groups/{groups['PROFILE']['id']}", json={"threshold": 1},
                        headers=auth("harbor_admin")).status_code == 404


def test_audit_chain(client, db, seed):
    groups, _, _ = _ids(client)
    client.patch(f"{API}/question-groups/{groups['PROFILE']['id']}", json={"threshold": 9}, headers=auth("compliance"))
    assert audit.verify_chain(db, seed.tenants["annx-summit"].id).ok


# ---------------------------------------------------------------- engine unit checks


def test_condition_paths():
    expr = {"and": [{">=": [{"var": "owner.age"}, 75]}, {"==": [{"var": ["answers.X", "no"]}, "yes"]}]}
    assert engine.condition_paths(expr) == {"owner.age", "answers.X"}
    assert engine.check_condition(expr, {"X"}) == []
    assert engine.check_condition(expr, set()) == ["'answers.X' must refer to a question asked before this one"]
