"""Business-rule validation of profiles in a carrier message (SPEC §3.4 step 2.3).

Every check below is either stated in the sources or required to make a profile usable later; each error names the
field it concerns. Checks that are prototype decisions are marked [Derived] (recorded in docs/annx/02-increment-log).
"""

import re

from annx.products.message_format import DistributorProfileIn, ProductProfileIn
from app.modules.rules.engine import RuleLogicError, validate_logic

# MVP scope: "one carrier's fixed and indexed annuity products" (SPEC §6). Product type codes follow LifeAnnx.
MVP_PRODUCT_TYPES = {"fia": "Fixed indexed annuity", "myga": "Multi-year guaranteed (fixed) annuity"}

US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA",
    "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR",
    "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
}
RULE_CODE = re.compile(r"^[A-Z0-9][A-Z0-9-]{1,31}$")


def _err(field: str, message: str) -> dict:
    return {"field": field, "message": message}


def validate_distributor_profile(p: DistributorProfileIn, distributor_codes: set[str]) -> list[dict]:
    errors = []
    if p.distributor_partner_code not in distributor_codes:
        errors.append(_err("distributor_partner_code",
                           f"no distributor partner with code {p.distributor_partner_code!r} [Derived]"))
    return errors


def validate_product_profile(p: ProductProfileIn, linkable_codes: set[str]) -> list[dict]:
    errors = []
    if p.product_type not in MVP_PRODUCT_TYPES:
        errors.append(_err("product_type", f"product type {p.product_type!r} is outside the MVP scope "
                                           "(fixed and indexed annuities: fia, myga)"))
    if not p.states_available:
        errors.append(_err("states_available", "at least one state is required [Derived]"))
    unknown = sorted(set(p.states_available) - US_STATES)
    if unknown:
        errors.append(_err("states_available", f"unknown state codes {unknown}"))
    if not 0 <= p.issue_age.min <= p.issue_age.max <= 120:
        errors.append(_err("issue_age", "issue ages must satisfy 0 ≤ min ≤ max ≤ 120 [Derived]"))
    if not 0 < p.premium.min <= p.premium.max:
        errors.append(_err("premium", "premium must satisfy 0 < min ≤ max [Derived]"))
    if p.surrender_period_years < 0:
        errors.append(_err("surrender_period_years", "surrender period cannot be negative"))
    seen: set[str] = set()
    for i, rule in enumerate(p.rules):
        where = f"rules[{i}]"
        if not RULE_CODE.match(rule.code):
            errors.append(_err(f"{where}.code", f"rule code {rule.code!r} must be upper-case letters, digits and -"))
        if rule.code in seen:
            errors.append(_err(f"{where}.code", f"duplicate rule code {rule.code}"))
        seen.add(rule.code)
        try:
            validate_logic(rule.logic)
        except RuleLogicError as exc:  # unknown operators are rejected (SPEC §7, rules as data)
            errors.append(_err(f"{where}.logic", f"{rule.code}: {exc}"))
    if not p.distributor_profiles:
        errors.append(_err("distributor_profiles", "a product must bind to at least one distributor profile"))
    missing = sorted(set(p.distributor_profiles) - linkable_codes)
    if missing:
        errors.append(_err("distributor_profiles", f"no valid distributor profile with code(s) {missing}"))
    return errors
