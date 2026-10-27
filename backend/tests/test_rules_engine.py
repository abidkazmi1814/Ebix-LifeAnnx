import copy

import pytest

from app.modules.cases.models import product_line
from app.modules.rules import engine
from app.modules.rules.schemas import RuleSetCreate
from app.seed_data import EXPECTED_FINDINGS, NIGO_RULE_SET, SAMPLE_CASES


def _specs(rule_set=NIGO_RULE_SET):
    parsed = RuleSetCreate.model_validate(rule_set)
    return [
        engine.RuleSpec(code=r.code, severity=r.severity, field=r.field, applies_to=tuple(r.applies_to), when=r.when,
                        logic=r.logic, message=r.message, fix=r.fix, owner=r.owner, rule_set_id="rs-1",
                        rule_set_version=1)
        for r in parsed.rules
    ]


def _facts(spec):
    return engine.build_facts(spec["app_data"], product_type=spec["product_type"],
                              product_line=product_line(spec["product_type"]), carrier_name=spec["carrier_name"])


def test_seed_rule_set_has_twelve_rules():
    assert len(NIGO_RULE_SET["rules"]) == 12


@pytest.mark.parametrize("spec", SAMPLE_CASES, ids=[c["case_number"] for c in SAMPLE_CASES])
def test_sample_case_returns_exactly_expected_codes(spec):
    result = engine.evaluate_rules(_specs(), _facts(spec))
    expected = EXPECTED_FINDINGS[spec["case_number"]]
    got_blockers = sorted(f.rule_code for f in result.findings if f.severity == "blocker")
    got_warnings = sorted(f.rule_code for f in result.findings if f.severity == "warning")
    assert got_blockers == expected["blocker"]
    assert got_warnings == expected["warning"]
    assert result.score == engine.score(len(expected["blocker"]), len(expected["warning"]))
    assert len(result.findings) + len(result.passed) + len(result.not_applicable) == 12


def test_scores_for_sample_cases():
    scores = {c["case_number"]: engine.evaluate_rules(_specs(), _facts(c)).score for c in SAMPLE_CASES}
    assert scores == {"LA-1042": 0, "AN-2088": 40, "LA-1055": 94, "HV-3001": 82}


def test_results_are_deterministic():
    spec = SAMPLE_CASES[1]
    first = engine.evaluate_rules(_specs(), _facts(spec))
    for _ in range(25):
        shuffled = list(reversed(_specs()))
        again = engine.evaluate_rules(shuffled, _facts(copy.deepcopy(spec)))
        assert again == first
    assert engine.facts_hash(_facts(spec)) == engine.facts_hash(_facts(copy.deepcopy(spec)))


def test_findings_carry_code_version_severity_field_message_fix_owner():
    result = engine.evaluate_rules(_specs(), _facts(SAMPLE_CASES[0]))
    f = result.findings[0]
    assert set(f.as_dict()) == {"rule_code", "rule_version", "rule_set_id", "severity", "field", "message", "fix",
                                "owner"}
    assert [x.severity for x in result.findings] == sorted((x.severity for x in result.findings),
                                                           key=engine.SEVERITY_ORDER.get)


# ---------------------------------------------------------------- operator rejection


@pytest.mark.parametrize(
    "logic",
    [
        {"regex": [{"var": "a"}, ".*"]},
        {"filter": [{"var": "a"}, {"==": [1, 1]}]},
        {"and": [{"==": [1, 1]}, {"exec": "rm -rf"}]},
        {"==": [1, 1], "!=": [1, 2]},
        {"==": [1]},
        {"var": 5},
        {"==": [{"var": "a"}, {"set": 1}]},
    ],
)
def test_unknown_or_malformed_operators_rejected(logic):
    with pytest.raises(engine.RuleLogicError):
        engine.validate_logic(logic)


def test_unknown_operator_rejected_at_evaluation_too():
    with pytest.raises(engine.RuleLogicError):
        engine.evaluate({"map": [[1, 2], {"var": ""}]}, {})


def test_rule_schema_rejects_unknown_operator():
    bad = copy.deepcopy(NIGO_RULE_SET)
    bad["rules"][0]["logic"] = {"some": [{"var": "x"}, True]}
    with pytest.raises(ValueError, match="unknown operator 'some'"):
        RuleSetCreate.model_validate(bad)


# ---------------------------------------------------------------- operator semantics


DATA = {
    "a": {"b": 5, "s": "hello", "flag": True, "none": None},
    "items": [{"pct": 60}, {"pct": 40}, {"x": 1}],
    "dob": "1980-03-15",
}


@pytest.mark.parametrize(
    "expr,expected",
    [
        ({"var": "a.b"}, 5),
        ({"var": "a.missing"}, None),
        ({"var": ["a.missing", 7]}, 7),
        ({"var": "items.0.pct"}, 60),
        ({"var": "items.*.pct"}, [60, 40]),
        ({"==": [{"var": "a.b"}, 5]}, True),
        ({"==": [{"var": "a.b"}, "5"]}, False),  # no coercion
        ({"!=": [{"var": "a.flag"}, True]}, False),
        ({">": [{"var": "a.b"}, 4]}, True),
        ({">=": [{"var": "a.b"}, 5]}, True),
        ({"<": [{"var": "a.none"}, 4]}, False),  # null never compares
        ({"<=": ["a", 1]}, False),  # mixed types never compare
        ({"and": [True, {"var": "a.b"}]}, True),
        ({"and": [True, {"var": "a.none"}]}, False),
        ({"or": [False, 0, ""]}, False),
        ({"!": [{"var": "a.none"}]}, True),
        ({"in": ["ell", {"var": "a.s"}]}, True),
        ({"in": [40, {"var": "items.*.pct"}]}, True),
        ({"sum": [{"var": "items.*.pct"}]}, 100),
        ({"sum": [1, 2, 3]}, 6),
        ({"sum": [["a", 1]]}, None),
        ({"len": [{"var": "items"}]}, 3),
        ({"len": [{"var": "a.missing"}]}, 0),
        ({"age_on": [{"var": "dob"}, "2026-03-14"]}, 45),
        ({"age_on": [{"var": "dob"}, "2026-03-15"]}, 46),
        ({"age_on": ["not-a-date", "2026-03-15"]}, None),
    ],
)
def test_operator_semantics(expr, expected):
    engine.validate_logic(expr)
    assert engine.evaluate(expr, DATA) == expected


def test_score_formula_floors_at_zero():
    assert engine.score(0, 0) == 100
    assert engine.score(1, 1) == 76
    assert engine.score(6, 0) == 0


def test_derived_facts():
    facts = engine.build_facts(
        {"health": {"questions": [{"answer": "YES", "details": " "}, {"answer": "yes", "details": "ok"}]},
         "best_interest": {"rationale": "one two three"}},
        product_type="fia", product_line="annuity", carrier_name="x",
    )
    assert facts["derived"] == {"health_yes_missing_details": 1, "bi_rationale_words": 3}
