"""Transaction validation (SPEC FR-05, §3.3 steps 5.1–5.3, §9; LA-VAL-01…06; BR-VAL-01…05; US-05, US-17).

Pure functions over the transaction data, the product's carrier rules, the firm's restrictions in force and its
suitability configuration. The same inputs always give the same result in the same order (BR-VAL-05).

Order and sources (BR-VAL-01, BR-VAL-02): completeness of the application (`application`, PD-23), carrier product
rules (`carrier_profile`), firm restrictions (`firm_restriction`), suitability (`suitability`). Each result has a code,
source, field (a path into the wizard, e.g. `parties.owner.dob`, so the screen can link to it) and message.
"""

from dataclasses import dataclass
from datetime import date
from typing import Any

from annx.shelf import restrictions as rst
from annx.suitability import engine as suitability
from app.modules.rules.engine import RuleLogicError, age_on, evaluate

# carrier rule fields (the profile's vocabulary) → wizard fields
CARRIER_FIELDS = {
    "owner.dob": "parties.owner.dob",
    "annuitant.dob": "parties.annuitant.dob",
    "payment.premium": "payments.premium",
    "payment.method": "payments.method",
    "application.state": "application.state",
    "application.signed_date": "authorizations.signed_date",
    "plan.plan_type": "plan.plan_type",
}
# restriction type → wizard field the violation points at
RESTRICTION_FIELDS = {
    "availability": "application.state", "owner_type": "plan.owner_type", "plan": "plan.plan_type",
    "payment": "payments.method", "riders": "features.riders", "programs": "allocations.programs",
    "e_signature": "authorizations.e_signature",
}
EXCHANGE_METHODS = {"exchange_1035", "direct_transfer", "rollover"}


@dataclass(frozen=True)
class Requirement:
    code: str
    label: str
    reason: str


def requirements(data: dict) -> list[Requirement]:
    """Attachments the case needs (PD-08, PD-23): decided from the application's own answers."""
    plan, pay = data.get("plan") or {}, data.get("payments") or {}
    out = [Requirement("CLIENT_ID", "Client identification", "every application")]
    if pay.get("is_replacement"):
        out.append(Requirement("REPLACEMENT_FORM", "State replacement form", "the annuity replaces a policy"))
    if pay.get("method") in EXCHANGE_METHODS:
        out.append(Requirement("TRANSFER_PAPERWORK", "Exchange or transfer paperwork",
                               "funded by a 1035 exchange, transfer or rollover"))
    if plan.get("owner_type") == "trust":
        out.append(Requirement("TRUST_CERTIFICATE", "Certificate of trust", "the owner is a trust"))
    return out


def finding(code: str, source: str, field: str, message: str) -> dict:
    return {"code": code, "source": source, "field": field, "section": field.split(".")[0], "message": message}


# ---------------------------------------------------------------------------- 0. completeness (PD-23)


def completeness(data: dict, product: dict, today: date) -> list[dict]:
    """Form-level checks: required entries and totals. The sources list none individually (G-19)."""
    errs: list[dict] = []

    def add(code: str, field: str, message: str) -> None:
        errs.append(finding(code, "application", field, message))

    def need(value: Any, field: str, what: str) -> None:
        if value in (None, "", [], {}):
            add(f"APP-REQ-{field.upper().replace('.', '-')}", field, f"{what} is required")

    plan, parties, pay = data.get("plan") or {}, data.get("parties") or {}, data.get("payments") or {}
    need(plan.get("plan_type"), "plan.plan_type", "Plan type")
    need(plan.get("owner_type"), "plan.owner_type", "Owner type")
    owner = parties.get("owner") or {}
    for key, what in (("first_name", "Owner first name"), ("last_name", "Owner last name"),
                      ("dob", "Owner date of birth"), ("tax_id_last4", "Owner tax ID (last 4)"),
                      ("state", "Owner residence state")):
        need(owner.get(key), f"parties.owner.{key}", what)
    if plan.get("owner_type") == "joint":
        joint = parties.get("joint_owner") or {}
        for key, what in (("first_name", "Joint owner first name"), ("last_name", "Joint owner last name"),
                          ("dob", "Joint owner date of birth")):
            need(joint.get(key), f"parties.joint_owner.{key}", what)
    if not parties.get("annuitant_same_as_owner", True):
        ann = parties.get("annuitant") or {}
        for key, what in (("first_name", "Annuitant first name"), ("last_name", "Annuitant last name"),
                          ("dob", "Annuitant date of birth")):
            need(ann.get(key), f"parties.annuitant.{key}", what)
    bens = parties.get("beneficiaries") or []
    primary = [b for b in bens if b.get("kind", "primary") == "primary"]
    if not primary:
        add("APP-BEN-PRIMARY", "parties.beneficiaries", "Name at least one primary beneficiary")
    for kind, group in (("primary", primary), ("contingent", [b for b in bens if b.get("kind") == "contingent"])):
        if group and round(sum(b.get("percent") or 0 for b in group), 2) != 100:
            add(f"APP-BEN-{kind.upper()}-TOTAL", "parties.beneficiaries",
                f"{kind.title()} beneficiary shares must total 100%")
    for i, b in enumerate(bens):
        if not b.get("name") or not b.get("relationship"):
            add("APP-BEN-INCOMPLETE", f"parties.beneficiaries.{i}",
                f"Beneficiary {i + 1} needs a name and relationship")

    need(pay.get("premium"), "payments.premium", "Premium")
    need(pay.get("method"), "payments.method", "Payment method")
    if pay.get("is_replacement") is None:
        add("APP-REQ-PAYMENTS-IS_REPLACEMENT", "payments.is_replacement",
            "State whether this annuity replaces an existing policy")
    if (pay.get("is_replacement") or pay.get("method") in EXCHANGE_METHODS) and not any(
            x.get("company") and x.get("policy_number") for x in pay.get("exchanges") or []):
        add("APP-EXCHANGE-DETAILS", "payments.exchanges",
            "Give the company and policy number of the policy being replaced or exchanged")

    if product.get("allocations"):
        allocs = (data.get("allocations") or {}).get("allocations") or []
        if round(sum(a.get("percent") or 0 for a in allocs), 2) != 100:
            add("APP-ALLOC-TOTAL", "allocations.allocations", "Allocations must total 100%")

    payout = data.get("payout") or {}
    need(payout.get("payout_option"), "payout.payout_option", "Payout option")
    if payout.get("payout_option") not in (None, "none_deferred"):
        need(payout.get("annuity_date"), "payout.annuity_date", "Annuity date")

    auth = data.get("authorizations") or {}
    if not auth.get("disclosure_acknowledged"):
        add("APP-DISCLOSURE", "authorizations.disclosure_acknowledged",
            "The client must acknowledge the disclosure")
    if pay.get("is_replacement") and not auth.get("replacement_notice_signed"):
        add("APP-REPLACEMENT-NOTICE", "authorizations.replacement_notice_signed",
            "A replacement needs the signed replacement notice")
    need(auth.get("signed_date"), "authorizations.signed_date", "Signature date")
    if auth.get("signed_date") and auth["signed_date"] > today.isoformat():
        add("APP-SIGNED-FUTURE", "authorizations.signed_date",
            "The signature date cannot be in the future")

    prods = (data.get("producers") or {}).get("producers") or []
    if not prods:
        add("APP-PRODUCER", "producers.producers", "Name at least one producer")
    elif round(sum(p.get("split_percent") or 0 for p in prods), 2) != 100:
        add("APP-SPLIT-TOTAL", "producers.producers", "Producer splits must total 100%")
    return errs


def required_fields(data: dict, product: dict) -> list[str]:
    """The entries `completeness` requires for this application, in wizard order, so the wizard can mark them before
    they are missing (user decision 2026-10-28: required fields are marked and Validate waits for them). Kept next
    to `completeness` with the same conditions; test_required_fields checks the two agree."""
    plan, parties, pay = data.get("plan") or {}, data.get("parties") or {}, data.get("payments") or {}
    out = ["plan.plan_type", "plan.owner_type",
           *(f"parties.owner.{k}" for k in ("first_name", "last_name", "dob", "tax_id_last4", "state"))]
    if plan.get("owner_type") == "joint":
        out += [f"parties.joint_owner.{k}" for k in ("first_name", "last_name", "dob")]
    if not parties.get("annuitant_same_as_owner", True):
        out += [f"parties.annuitant.{k}" for k in ("first_name", "last_name", "dob")]
    out.append("parties.beneficiaries")
    out += ["payments.premium", "payments.method", "payments.is_replacement"]
    if pay.get("is_replacement") or pay.get("method") in EXCHANGE_METHODS:
        out.append("payments.exchanges")
    if product.get("allocations"):
        out.append("allocations.allocations")
    out.append("payout.payout_option")
    if (data.get("payout") or {}).get("payout_option") not in (None, "none_deferred"):
        out.append("payout.annuity_date")
    out.append("authorizations.disclosure_acknowledged")
    if pay.get("is_replacement"):
        out.append("authorizations.replacement_notice_signed")
    out += ["authorizations.signed_date", "producers.producers"]
    return out


# ---------------------------------------------------------------------------- 1. carrier product rules


def carrier_facts(data: dict, state: str) -> dict:
    """The transaction in the carrier profile's vocabulary (owner.dob, payment.premium, application.state…)."""
    parties, pay, auth = data.get("parties") or {}, data.get("payments") or {}, data.get("authorizations") or {}
    owner = parties.get("owner") or {}
    annuitant = owner if parties.get("annuitant_same_as_owner", True) else (parties.get("annuitant") or {})
    return {"owner": owner, "annuitant": annuitant,
            "payment": {"premium": pay.get("premium"), "method": pay.get("method")},
            "plan": data.get("plan") or {},
            "application": {"state": state, "signed_date": auth.get("signed_date")}}


def _value(facts: dict, path: str) -> Any:
    node: Any = facts
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return node


def carrier_rules(rules: list[dict], facts: dict) -> tuple[list[dict], list[dict], list[str]]:
    """Evaluate the profile's rules. A rule whose data is not entered yet is skipped (completeness reports the
    missing entry). Returns (errors, warnings, skipped rule codes)."""
    errors, warnings, skipped = [], [], []
    for rule in sorted(rules, key=lambda r: r["code"]):
        if any(_value(facts, p) in (None, "") for p in suitability.condition_paths(rule["logic"])):
            skipped.append(rule["code"])
            continue
        try:
            ok = bool(evaluate(rule["logic"], facts))
        except RuleLogicError:
            ok = False
        if not ok:
            field = CARRIER_FIELDS.get(rule["field"], rule["field"])
            f = finding(rule["code"], "carrier_profile", field, rule["message"])
            (errors if rule["severity"] == "blocker" else warnings).append(f)
    return errors, warnings, skipped


# ---------------------------------------------------------------------------- 2. firm restrictions


def restriction_facts(data: dict, transaction_type: str, state: str, on: date) -> dict:
    parties, pay = data.get("parties") or {}, data.get("payments") or {}
    owner = parties.get("owner") or {}
    annuitant = owner if parties.get("annuitant_same_as_owner", True) else (parties.get("annuitant") or {})
    auth = data.get("authorizations") or {}
    return {"transaction_type": transaction_type, "state": state,
            "owner_type": (data.get("plan") or {}).get("owner_type"),
            "plan": (data.get("plan") or {}).get("plan_type"),
            "payment_methods": [pay["method"]] if pay.get("method") else [],
            "owner_age": age_on(owner.get("dob"), on.isoformat()),
            "annuitant_age": age_on(annuitant.get("dob"), on.isoformat()),
            "riders": (data.get("features") or {}).get("riders") or [],
            "programs": (data.get("allocations") or {}).get("programs") or [],
            "e_signature": auth.get("e_signature")}


def restriction_findings(rules: list[rst.EffectiveRule], facts: dict) -> list[dict]:
    out = []
    for v in rst.check(rules, facts):
        field = RESTRICTION_FIELDS.get(v.restriction_type, "application")
        if v.restriction_type == "ages":
            field = "parties.annuitant.dob" if v.message.startswith("annuitant") else "parties.owner.dob"
        out.append(finding(f"RST-{v.restriction_type.upper().replace('_', '-')}", "firm_restriction", field, v.message))
    return out


# ---------------------------------------------------------------------------- 3. suitability


def suitability_findings(result: suitability.Result) -> tuple[list[dict], list[dict]]:
    errors = [finding(f"SUIT-{i.question_code}-REQ", "suitability", f"questions.answers.{i.question_code}", i.message)
              for i in result.errors]
    warnings = [finding(f"SUIT-{w.question_code}-WARN", "suitability", f"questions.answers.{w.question_code}",
                   f"“{w.question}”: {w.answer} — for reviewer attention") for w in result.warnings]
    warnings += [finding(f"SUIT-{a.question_code}-AUTOFAIL", "suitability", f"questions.answers.{a.question_code}",
                    f"“{a.question}”: {a.answer} — this answer sends the case to review") for a in result.auto_fail]
    return errors, warnings
