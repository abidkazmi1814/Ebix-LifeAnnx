"""Firm restrictions (SPEC FR-13, US-14; LA-RST-01…06; BR-RST-01…05).

Levels (BR-RST-01) and types (BR-RST-02) come from the specification; the structured values per type, how an
availability restriction targets products, and the code lists below are prototype choices (PD-18). How levels combine
is undefined in the specification (G-27); the prototype is cumulative and the most restrictive result wins (PD-04).
A restriction applies from its effective date; at validation that is compared with the validation date (PD-12).
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal
from annx.organization.models import PartnerProfile, PartnerType
from annx.products.models import ProductProfile
from annx.products.validation import US_STATES
from annx.review import notifications
from annx.shelf.models import Restriction, RestrictionLevel
from app.core.db import new_id, utcnow
from app.core.errors import ConflictError, NotFoundError, PermissionDenied, ValidationFailed
from app.modules.audit import service as audit

L = RestrictionLevel
TRANSACTION_TYPES = ("new_business", "subsequent_premium")  # the MVP transaction types (SPEC §6)
OWNER_TYPES = ("individual", "joint", "trust", "entity")
PLAN_TYPES = ("non_qualified", "traditional_ira", "roth_ira", "sep_ira", "inherited_ira")
PAYMENT_METHODS = ("check", "wire", "exchange_1035", "direct_transfer", "rollover")
LEVEL_ORDER = (L.CROSS_PRODUCT, L.CARRIER, L.PRODUCT, L.AVAILABILITY)  # broadest first, as inherited


class _Values(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AvailabilityValues(_Values):
    """Blocks the listed transaction types in the listed states."""

    transaction_types: list[Literal["new_business", "subsequent_premium"]] = Field(min_length=1)
    states: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _states(self) -> "AvailabilityValues":
        unknown = sorted(set(self.states) - US_STATES)
        if unknown:
            raise ValueError(f"unknown state codes: {', '.join(unknown)}")
        return self


def _allowed_model(choices: tuple[str, ...]) -> type[_Values]:
    class AllowedValues(_Values):
        allowed: list[str] = Field(min_length=1)

        @model_validator(mode="after")
        def _known(self) -> "AllowedValues":
            unknown = sorted(set(self.allowed) - set(choices))
            if unknown:
                raise ValueError(f"unknown values {', '.join(unknown)}; choose from {', '.join(choices)}")
            return self

    return AllowedValues


class AgeValues(_Values):
    party: Literal["owner", "annuitant"]
    min: int | None = Field(None, ge=0, le=120)
    max: int | None = Field(None, ge=0, le=120)

    @model_validator(mode="after")
    def _range(self) -> "AgeValues":
        if self.min is None and self.max is None:
            raise ValueError("give a minimum age, a maximum age or both")
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError("minimum age is above maximum age")
        return self


class ExcludedValues(_Values):
    excluded: list[str] = Field(min_length=1)


class ESignatureValues(_Values):
    allowed: bool


VALUE_MODELS: dict[str, type[_Values]] = {
    "availability": AvailabilityValues,
    "owner_type": _allowed_model(OWNER_TYPES),
    "plan": _allowed_model(PLAN_TYPES),
    "payment": _allowed_model(PAYMENT_METHODS),
    "ages": AgeValues,
    "riders": ExcludedValues,
    "programs": ExcludedValues,
    "e_signature": ESignatureValues,
}
RESTRICTION_TYPES = tuple(VALUE_MODELS)


# ---------------------------------------------------------------------------- checks


def _clean_values(restriction_type: str, values: dict) -> dict:
    try:
        model = VALUE_MODELS[restriction_type].model_validate(values)
    except ValidationError as exc:
        errors = [{"field": ".".join(str(x) for x in e["loc"]) or "values", "message": e["msg"]} for e in exc.errors()]
        raise ValidationFailed("invalid restriction values", {"errors": errors}) from exc
    out = model.model_dump(exclude_none=True)
    for key in ("allowed", "excluded", "states", "transaction_types"):
        if isinstance(out.get(key), list):
            out[key] = sorted(set(out[key]), key=str)
    return out


def _check_definition(db: Session, level: str, restriction_type: str, carrier: str | None,
                      product: str | None) -> None:
    if level not in L.__members__.values():
        raise ValidationFailed(f"unknown level {level!r}")
    if restriction_type not in VALUE_MODELS:
        raise ValidationFailed(f"unknown restriction type {restriction_type!r}")
    if (level == L.AVAILABILITY) != (restriction_type == "availability"):
        raise ValidationFailed("availability restrictions are set at the availability level, and only there")
    if level == L.CROSS_PRODUCT and (carrier or product):
        raise ValidationFailed("a cross-product restriction applies to every product; leave carrier and product empty")
    if level == L.CARRIER and (not carrier or product):
        raise ValidationFailed("a carrier restriction needs a carrier and no product")
    if level == L.PRODUCT and not (carrier and product):
        raise ValidationFailed("a product restriction needs a carrier and a product")
    if product and not carrier:
        raise ValidationFailed("a product is identified by carrier and product code")
    if carrier and db.scalar(select(PartnerProfile.id).where(
            PartnerProfile.partner_code == carrier, PartnerProfile.partner_type == PartnerType.CARRIER)) is None:
        raise ValidationFailed(f"no carrier with code {carrier!r}")
    if product and db.scalar(select(ProductProfile.id).join(
            PartnerProfile, PartnerProfile.tenant_id == ProductProfile.tenant_id).where(
            PartnerProfile.partner_code == carrier, ProductProfile.carrier_product_code == product).limit(1)) is None:
        raise ValidationFailed(f"carrier {carrier} has no product {product!r}")


def _require_firm_wide(p: AnnxPrincipal) -> None:
    if p.units_for("restriction.manage") is not None:
        raise PermissionDenied("restrictions apply to the whole firm; this needs 'restriction.manage' across all "
                               "business units")


def _not_before(effective: date, today: date, latest: Restriction | None = None) -> None:
    if effective < today:
        raise ValidationFailed("the effective date cannot be in the past [Derived]")
    if latest is not None and effective < latest.effective_date:
        raise ValidationFailed(f"the effective date cannot be before the current version's ({latest.effective_date})")


def _audit(db: Session, p: AnnxPrincipal, action: str, r: Restriction) -> None:
    audit.record(db, tenant_id=p.tenant_id, action=action, entity_type="restriction", entity_id=r.series_id,
                 payload={"version": r.version, "name": r.name, "level": r.level, "type": r.restriction_type,
                          "carrier": r.target_carrier_code, "product": r.target_product_code, "values": r.values,
                          "effective_date": r.effective_date.isoformat(), "ended": r.ended, "note": r.note},
                 actor_id=p.user_id or None, actor_kind="user" if p.user_id else "system")
    verb = {"annx.restriction.created": "new", "annx.restriction.changed": "changed",
            "annx.restriction.ended": "ending"}[action]
    notifications.change_alert(db, p.tenant_id, "restriction_change",
                               f"Restriction {verb}: {r.name} (from {r.effective_date.isoformat()})",
                               r.note or "Firm restriction change.", p.user_id or None)


# ---------------------------------------------------------------------------- changes (every change is a version)


def create(db: Session, p: AnnxPrincipal, *, name: str, level: str, restriction_type: str, values: dict,
           effective_date: date, target_carrier_code: str | None = None, target_product_code: str | None = None,
           note: str = "", today: date | None = None) -> Restriction:
    _require_firm_wide(p)
    carrier, product = target_carrier_code or None, target_product_code or None
    _check_definition(db, level, restriction_type, carrier, product)
    _not_before(effective_date, today or utcnow().date())
    r = Restriction(tenant_id=p.tenant_id, series_id=new_id(), version=1, name=name.strip(), level=level,
                    restriction_type=restriction_type, target_carrier_code=carrier, target_product_code=product,
                    values=_clean_values(restriction_type, values), effective_date=effective_date, note=note,
                    created_by=p.user_id or None)
    db.add(r)
    db.flush()
    _audit(db, p, "annx.restriction.created", r)
    return r


def change(db: Session, p: AnnxPrincipal, series_id: str, *, values: dict, effective_date: date, note: str = "",
           name: str | None = None, today: date | None = None) -> Restriction:
    _require_firm_wide(p)
    latest = latest_version(db, p.tenant_id, series_id)
    if latest.ended:
        raise ConflictError("this restriction has been ended; create a new one")
    _not_before(effective_date, today or utcnow().date(), latest)
    r = _next(latest, values=_clean_values(latest.restriction_type, values), effective_date=effective_date,
              note=note, name=(name or latest.name).strip(), created_by=p.user_id or None)
    db.add(r)
    db.flush()
    _audit(db, p, "annx.restriction.changed", r)
    return r


def end(db: Session, p: AnnxPrincipal, series_id: str, *, effective_date: date, note: str = "",
        today: date | None = None) -> Restriction:
    _require_firm_wide(p)
    latest = latest_version(db, p.tenant_id, series_id)
    if latest.ended:
        raise ConflictError("this restriction has already been ended")
    _not_before(effective_date, today or utcnow().date(), latest)
    r = _next(latest, values=latest.values, effective_date=effective_date, note=note, name=latest.name, ended=True,
              created_by=p.user_id or None)
    db.add(r)
    db.flush()
    _audit(db, p, "annx.restriction.ended", r)
    return r


def _next(latest: Restriction, **changes: object) -> Restriction:
    return Restriction(tenant_id=latest.tenant_id, series_id=latest.series_id, version=latest.version + 1,
                       level=latest.level, restriction_type=latest.restriction_type,
                       target_carrier_code=latest.target_carrier_code, target_product_code=latest.target_product_code,
                       **changes)


# ---------------------------------------------------------------------------- reads


def versions(db: Session, tenant_id: str, series_id: str | None = None) -> list[Restriction]:
    q = select(Restriction).where(Restriction.tenant_id == tenant_id)
    if series_id:
        q = q.where(Restriction.series_id == series_id)
    return list(db.scalars(q.order_by(Restriction.series_id, Restriction.version)))


def latest_version(db: Session, tenant_id: str, series_id: str) -> Restriction:
    r = db.scalar(select(Restriction).where(Restriction.tenant_id == tenant_id, Restriction.series_id == series_id)
                  .order_by(Restriction.version.desc()).limit(1))
    if r is None:
        raise NotFoundError("restriction not found")
    return r


def version_on(rows: list[Restriction], on: date) -> Restriction | None:
    """The version in force on a date: the latest effective date not after it (ties → higher version)."""
    live = [r for r in rows if r.effective_date <= on]
    return max(live, key=lambda r: (r.effective_date, r.version)) if live else None


def in_force(db: Session, tenant_id: str, on: date) -> list[Restriction]:
    by_series: dict[str, list[Restriction]] = defaultdict(list)
    for r in versions(db, tenant_id):
        by_series[r.series_id].append(r)
    out = []
    for rows in by_series.values():
        current = version_on(rows, on)
        if current is not None and not current.ended:
            out.append(current)
    return out


def status_on(rows: list[Restriction], on: date) -> str:
    current = version_on(rows, on)
    if current is None:
        return "scheduled"
    if current.ended:
        return "ended"
    return "change_scheduled" if max(r.version for r in rows) > current.version else "in_force"


def count(db: Session, tenant_id: str) -> int:
    return db.scalar(select(func.count(func.distinct(Restriction.series_id))).where(
        Restriction.tenant_id == tenant_id)) or 0


# ---------------------------------------------------------------------------- effective rule (US-14) and checks


def applies(r: Restriction, carrier: str | None, product: str | None) -> bool:
    if r.target_carrier_code is None:
        return True
    if r.target_carrier_code != carrier:
        return False
    return r.target_product_code is None or r.target_product_code == product


@dataclass
class EffectiveRule:
    restriction_type: str
    party: str | None
    value: dict
    sources: list[Restriction] = field(default_factory=list)
    conflict: str | None = None


def effective(db: Session, tenant_id: str, carrier: str | None, product: str | None, on: date) -> list[EffectiveRule]:
    """Every restriction in force for the product, grouped by type, combined most-restrictive-wins (PD-04)."""
    groups: dict[tuple[str, str | None], list[Restriction]] = defaultdict(list)
    for r in in_force(db, tenant_id, on):
        if applies(r, carrier, product):
            groups[(r.restriction_type, r.values.get("party"))].append(r)
    rules = []
    for (rtype, party), rows in sorted(groups.items(), key=lambda kv: (RESTRICTION_TYPES.index(kv[0][0]),
                                                                       kv[0][1] or "")):
        rows.sort(key=lambda r: (LEVEL_ORDER.index(L(r.level)), r.name))
        rules.append(_combine(rtype, party, rows))
    return rules


def _combine(rtype: str, party: str | None, rows: list[Restriction]) -> EffectiveRule:
    vals = [r.values for r in rows]
    rule = EffectiveRule(rtype, party, {}, rows)
    if rtype == "availability":
        rule.value = {"blocked": [{"transaction_types": v["transaction_types"], "states": v["states"]} for v in vals]}
    elif rtype in ("owner_type", "plan", "payment"):
        allowed = set(vals[0]["allowed"])
        for v in vals[1:]:
            allowed &= set(v["allowed"])
        rule.value = {"allowed": sorted(allowed)}
        if not allowed:
            rule.conflict = "the levels together allow nothing"
    elif rtype == "ages":
        mins = [v["min"] for v in vals if "min" in v]
        maxs = [v["max"] for v in vals if "max" in v]
        rule.value = {"party": party, **({"min": max(mins)} if mins else {}), **({"max": min(maxs)} if maxs else {})}
        if mins and maxs and max(mins) > min(maxs):
            rule.conflict = "the levels together allow no age"
    elif rtype in ("riders", "programs"):
        rule.value = {"excluded": sorted({x for v in vals for x in v["excluded"]})}
    elif rtype == "e_signature":
        rule.value = {"allowed": all(v["allowed"] for v in vals)}
    return rule


@dataclass(frozen=True)
class Violation:
    restriction_type: str
    message: str
    series_ids: tuple[str, ...]


def check(rules: list[EffectiveRule], facts: dict) -> list[Violation]:
    """Compare transaction facts with the effective rules. A fact that is not given is not checked here — whether it
    is required is the validator's concern (increment 6). Facts: transaction_type, state, owner_type, plan,
    payment_methods, owner_age, annuitant_age, riders, programs, e_signature."""
    out = []

    def fail(rule: EffectiveRule, message: str, rows: list[Restriction] | None = None) -> None:
        out.append(Violation(rule.restriction_type, message, tuple(r.series_id for r in (rows or rule.sources))))

    for rule in rules:
        t, v = rule.restriction_type, rule.value
        if t == "availability" and facts.get("transaction_type") and facts.get("state"):
            for r in rule.sources:
                if facts["transaction_type"] in r.values["transaction_types"] and facts["state"] in r.values["states"]:
                    fail(rule, f"{facts['transaction_type'].replace('_', ' ')} is not available in {facts['state']} "
                               f"({r.name})", [r])
        elif t in ("owner_type", "plan") and facts.get(t) and facts[t] not in v["allowed"]:
            allowed = ", ".join(v["allowed"]) or "none"
            fail(rule, f"{t.replace('_', ' ')} {facts[t]!r} is not allowed; allowed: {allowed}")
        elif t == "payment":
            bad = sorted(set(facts.get("payment_methods") or []) - set(v["allowed"]))
            if bad:
                allowed = ", ".join(v["allowed"]) or "none"
                fail(rule, f"payment method {', '.join(bad)} is not allowed; allowed: {allowed}")
        elif t == "ages":
            age = facts.get(f"{rule.party}_age")
            if age is not None and (age < v.get("min", 0) or age > v.get("max", 200)):
                fail(rule, f"{rule.party} age {age} is outside {v.get('min', 0)}–{v.get('max', '∞')}")
        elif t in ("riders", "programs"):
            bad = sorted(set(facts.get(t) or []) & set(v["excluded"]))
            if bad:
                fail(rule, f"{t[:-1]} {', '.join(bad)} is not allowed")
        elif t == "e_signature" and facts.get("e_signature") and not v["allowed"]:
            fail(rule, "e-signature is not allowed")
    return out
