"""Deterministic completeness checks for a best-interest review (versioned with CHECKS_VERSION).

These check that the recommendation is *documented*, not that it is suitable. Thresholds are
illustrative MVP defaults, not legal advice; firms would configure them per their procedures.
"""

from typing import Any

from app.modules.rules.engine import word_count

CHECKS_VERSION = "bi-checks-1.0"
MIN_RATIONALE_WORDS = 40
CONCENTRATION_LIMIT = 0.50  # premium / net worth

PROFILE_REQUIRED = [
    "age", "annual_income", "net_worth", "liquid_net_worth", "liquidity_needs", "investment_objective",
    "risk_tolerance", "time_horizon_years", "tax_status", "financial_experience",
]
DISCLOSURES_REQUIRED = ["buyers_guide", "product_disclosure", "surrender_charges",
                        "producer_relationship_and_compensation"]


def _num(v: Any) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _result(code: str, title: str, severity: str, passed: bool, message: str, field: str) -> dict:
    return {"code": code, "title": title, "severity": severity, "passed": passed, "message": message, "field": field}


def run_checks(review: dict) -> list[dict]:
    profile = review.get("consumer_profile") or {}
    rec = review.get("recommendation") or {}
    disclosures = review.get("disclosures") or {}
    replacement = review.get("replacement") or {}
    alternatives = review.get("alternatives") or []
    out: list[dict] = []

    missing = [f for f in PROFILE_REQUIRED if profile.get(f) in (None, "")]
    out.append(_result(
        "BI-PROFILE", "Consumer profile complete", "blocker", not missing,
        "All required profile fields recorded." if not missing else f"Missing profile fields: {', '.join(missing)}.",
        "consumer_profile",
    ))

    words = word_count(review.get("rationale"))
    out.append(_result(
        "BI-RATIONALE", "Rationale documented", "blocker", words >= MIN_RATIONALE_WORDS,
        f"Rationale has {words} words (minimum {MIN_RATIONALE_WORDS}).", "rationale",
    ))

    documented = [a for a in alternatives if isinstance(a, dict) and str(a.get("description", "")).strip()
                  and str(a.get("reason_not_selected", "")).strip()]
    out.append(_result(
        "BI-ALTERNATIVES", "Alternatives considered", "blocker", bool(documented),
        f"{len(documented)} alternative(s) recorded with a reason not selected." if documented
        else "No alternative recorded with a reason it was not selected.",
        "alternatives",
    ))

    surrender, horizon = _num(rec.get("surrender_period_years")), _num(profile.get("time_horizon_years"))
    if surrender is None or horizon is None:
        ok, msg = False, "Surrender period or time horizon is missing."
    else:
        ok = surrender <= horizon
        msg = (f"Surrender period {surrender:g} yrs is within the {horizon:g}-yr time horizon." if ok
               else f"Surrender period {surrender:g} yrs is longer than the {horizon:g}-yr time horizon.")
    out.append(_result("BI-SURRENDER-HORIZON", "Surrender period within time horizon", "blocker", ok, msg,
                       "recommendation.surrender_period_years"))

    liquid, needs, premium = _num(profile.get("liquid_net_worth")), _num(profile.get("liquidity_needs")), _num(
        rec.get("premium"))
    if liquid is None or needs is None or premium is None:
        ok, msg = False, "Liquid net worth, liquidity needs or premium is missing."
    else:
        remaining = liquid - premium
        ok = remaining >= needs
        msg = (f"Liquid assets after premium ({remaining:,.0f}) "
               f"{'cover' if ok else 'do not cover'} stated liquidity needs ({needs:,.0f}).")
    out.append(_result("BI-LIQUIDITY", "Liquidity preserved", "blocker", ok, msg, "consumer_profile.liquidity_needs"))

    net_worth = _num(profile.get("net_worth"))
    if net_worth is None or premium is None or net_worth <= 0:
        ok, msg = False, "Net worth or premium is missing, so concentration cannot be checked."
    else:
        share = premium / net_worth
        ok = share <= CONCENTRATION_LIMIT
        msg = f"Premium is {share:.0%} of net worth (review threshold {CONCENTRATION_LIMIT:.0%})."
    out.append(_result("BI-CONCENTRATION", "Concentration", "warning", ok, msg, "recommendation.premium"))

    if replacement.get("is_replacement"):
        gaps = []
        if replacement.get("comparison_completed") is not True:
            gaps.append("comparison completed")
        if _num(replacement.get("existing_surrender_charge")) is None:  # 0 is a valid answer
            gaps.append("existing surrender charge")
        if not str(replacement.get("benefits_lost") or "").strip():
            gaps.append("benefits lost")
        out.append(_result(
            "BI-REPLACEMENT", "Replacement comparison (1035 / exchange)", "blocker", not gaps,
            "Replacement comparison documented." if not gaps else f"Replacement comparison missing: {', '.join(gaps)}.",
            "replacement",
        ))

    missing_disc = [d for d in DISCLOSURES_REQUIRED if disclosures.get(d) is not True]
    out.append(_result(
        "BI-DISCLOSURES", "Required disclosures delivered", "blocker", not missing_disc,
        "All required disclosures recorded." if not missing_disc
        else f"Disclosures not recorded: {', '.join(missing_disc)}.",
        "disclosures",
    ))
    return out
