"""Wizard sections and their fields (SPEC FR-04, LA-TXN-02; prototype default PD-21).

The specification lists the sections but not their fields — those come from the pilot carrier's profiles and forms
(G-19). The fields here are a synthetic stand-in. Saving checks only the shape of what is entered (types, ranges,
codes) so that progress can be saved at any point (LA-TXN-08); completeness is checked by validation (increment 6).
No full tax identifier is collected — only its last four digits — because the prototype runs on synthetic data.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from annx.shelf.restrictions import OWNER_TYPES, PAYMENT_METHODS, PLAN_TYPES
from app.core.errors import ValidationFailed

SECTIONS = ("plan", "features", "parties", "payments", "allocations", "payout", "authorizations", "questions",
            "producers")
SECTION_LABELS = {
    "plan": "Plan", "features": "Features", "parties": "Parties", "payments": "Payments",
    "allocations": "Allocations and programs", "payout": "Payout", "authorizations": "Authorizations",
    "questions": "Client questions", "producers": "Producer and splits",
}
PROGRAMS = ("dollar_cost_averaging", "systematic_withdrawal", "auto_rebalancing")
PAYOUT_OPTIONS = ("none_deferred", "life_only", "life_with_period_certain", "period_certain", "joint_life")
RELATIONSHIPS = ("spouse", "child", "parent", "sibling", "trust", "estate", "other")


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Plan(_Section):
    plan_type: Literal[PLAN_TYPES] | None = None  # type: ignore[valid-type]
    owner_type: Literal[OWNER_TYPES] | None = None  # type: ignore[valid-type]


class Features(_Section):
    riders: list[str] = []


class Person(_Section):
    first_name: str | None = Field(None, max_length=80)
    last_name: str | None = Field(None, max_length=80)
    dob: date | None = None
    tax_id_last4: str | None = Field(None, pattern=r"^\d{4}$")
    state: str | None = Field(None, pattern=r"^[A-Z]{2}$")
    email: str | None = Field(None, max_length=200)


class Beneficiary(_Section):
    name: str | None = Field(None, max_length=160)
    relationship: Literal[RELATIONSHIPS] | None = None  # type: ignore[valid-type]
    kind: Literal["primary", "contingent"] = "primary"
    percent: float | None = Field(None, ge=0, le=100)


class Parties(_Section):
    owner: Person = Person()
    joint_owner: Person | None = None
    annuitant_same_as_owner: bool = True
    annuitant: Person | None = None
    beneficiaries: list[Beneficiary] = []


class Exchange(_Section):
    company: str | None = Field(None, max_length=160)
    policy_number: str | None = Field(None, max_length=40)
    amount: float | None = Field(None, ge=0)


class Payments(_Section):
    premium: float | None = Field(None, ge=0, le=100_000_000)
    method: Literal[PAYMENT_METHODS] | None = None  # type: ignore[valid-type]
    is_replacement: bool | None = None
    exchanges: list[Exchange] = []  # 1035 exchanges and replaced policies


class Allocation(_Section):
    code: str
    percent: float = Field(ge=0, le=100)


class Allocations(_Section):
    allocations: list[Allocation] = []
    programs: list[Literal[PROGRAMS]] = []  # type: ignore[valid-type]


class Payout(_Section):
    annuity_date: date | None = None
    payout_option: Literal[PAYOUT_OPTIONS] | None = None  # type: ignore[valid-type]


class Authorizations(_Section):
    e_signature: bool | None = None
    disclosure_acknowledged: bool | None = None
    replacement_notice_signed: bool | None = None
    signed_date: date | None = None


class Questions(_Section):
    answers: dict[str, str | list[str]] = {}


class Producer(_Section):
    name: str = Field(max_length=160)
    rep_code: str | None = Field(None, max_length=20)
    user_id: str | None = None
    split_percent: float = Field(ge=0, le=100)


class Producers(_Section):
    producers: list[Producer] = []


MODELS: dict[str, type[_Section]] = {
    "plan": Plan, "features": Features, "parties": Parties, "payments": Payments, "allocations": Allocations,
    "payout": Payout, "authorizations": Authorizations, "questions": Questions, "producers": Producers,
}


def clean(section: str, value: dict) -> dict:
    """Check the shape of one section and return it in canonical JSON form."""
    if section not in MODELS:
        raise ValidationFailed(f"unknown section {section!r}")
    try:
        model = MODELS[section].model_validate(value)
    except ValidationError as exc:
        errors = [{"field": f"{section}." + ".".join(str(x) for x in e["loc"]), "message": e["msg"]}
                  for e in exc.errors()]
        raise ValidationFailed(f"{SECTION_LABELS[section]}: some entries are not valid", {"errors": errors}) from exc
    return model.model_dump(mode="json")


def owner_name(data: dict) -> str:
    owner = (data.get("parties") or {}).get("owner") or {}
    return " ".join(x for x in (owner.get("first_name"), owner.get("last_name")) if x)
