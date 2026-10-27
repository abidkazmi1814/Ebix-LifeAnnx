"""Distributor product shelf and product selection (SPEC FR-12, US-04, US-13; LA-SHF-01…03; BR-SHF-01…03, BR-TXN-01).

A carrier product is *available* to a distributor in an environment when the carrier's product profile there is
Active and is linked to an Active distributor profile carrying the distributor's partner code (increment 2). The
distributor then switches it on or off per environment, firm-wide or per business unit — the prototype reading of
"correspondent" (PD-16). Products are switched by carrier product code; the carrier's active version is offered.
"""

from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal
from annx.organization.models import BusinessUnit, PartnerProfile, PartnerType
from annx.products import service as products
from annx.products.models import DistributorProfile, Environment, ProductProfile, ProfileLink, ProfileStatus
from annx.products.validation import US_STATES
from annx.review import notifications
from annx.shelf import restrictions
from annx.shelf.models import ActivationMode, ProductActivation, ShelfSetting, ShelfState
from app.core.db import utcnow
from app.core.errors import ConflictError, PermissionDenied, ValidationFailed
from app.modules.audit import service as audit
from app.modules.identity.models import Tenant, User

SELECTION_ACTIONS = ("transaction.create", "shelf.manage", "restriction.manage")


@dataclass
class Available:
    carrier_code: str
    carrier_name: str
    profile: ProductProfile


def _environment(env: str) -> str:
    if env not in Environment.__members__.values():
        raise ValidationFailed(f"unknown environment {env!r}")
    return env


def available_products(db: Session, distributor_code: str, env: str) -> dict[tuple[str, str], Available]:
    """Carrier products this distributor may sell in the environment, keyed by (carrier code, product code)."""
    carriers = {t: (code, name) for t, code, name in db.execute(
        select(PartnerProfile.tenant_id, PartnerProfile.partner_code, Tenant.name)
        .join(Tenant, Tenant.id == PartnerProfile.tenant_id).where(PartnerProfile.partner_type == PartnerType.CARRIER))}
    for tenant_id in carriers:  # what a scheduler would do (SPEC §7): apply carrier activations that are due
        products.apply_schedule(db, tenant_id)
    rows = db.scalars(
        select(ProductProfile)
        .join(ProfileLink, (ProfileLink.product_profile_id == ProductProfile.id)
              & (ProfileLink.tenant_id == ProductProfile.tenant_id))
        .join(DistributorProfile, DistributorProfile.id == ProfileLink.distributor_profile_id)
        .where(ProductProfile.environment == env, ProductProfile.status == ProfileStatus.ACTIVE,
               DistributorProfile.status == ProfileStatus.ACTIVE,
               DistributorProfile.distributor_partner_code == distributor_code)
        .order_by(ProductProfile.activated_at))
    out: dict[tuple[str, str], Available] = {}
    for prof in rows:  # several active versions → the most recently activated one is offered
        if prof.tenant_id in carriers:
            code, name = carriers[prof.tenant_id]
            out[(code, prof.carrier_product_code)] = Available(code, name, prof)
    return out


# ---------------------------------------------------------------------------- settings


def _settings_rows(db: Session, tenant_id: str, env: str) -> list[ProductActivation]:
    return list(db.scalars(select(ProductActivation).where(
        ProductActivation.tenant_id == tenant_id, ProductActivation.environment == env)
        .order_by(ProductActivation.position)))


Settings = dict[str | None, ProductActivation]  # business unit, or None for firm-wide → latest change


def current_settings(db: Session, tenant_id: str, env: str) -> dict[tuple[str, str], Settings]:
    """(carrier, product) → current setting per business unit (None = firm-wide)."""
    out: dict[tuple[str, str], Settings] = {}
    for row in _settings_rows(db, tenant_id, env):
        out.setdefault((row.carrier_code, row.carrier_product_code), {})[row.business_unit_id] = row
    return out


def _parents(db: Session, tenant_id: str) -> dict[str, str | None]:
    q = select(BusinessUnit.id, BusinessUnit.parent_id).where(BusinessUnit.tenant_id == tenant_id)
    return dict(db.execute(q).all())


def state_for_unit(settings: Settings, unit_id: str | None,
                   parents: dict[str, str | None]) -> tuple[str, ProductActivation | None]:
    """The nearest explicit setting from the unit up to the firm wins; nothing set means off (PD-16)."""
    u = unit_id
    while u is not None:
        row = settings.get(u)
        if row is not None and row.state != ShelfState.INHERIT:
            return row.state, row
        u = parents.get(u)
    row = settings.get(None)
    return (row.state, row) if row is not None else (ShelfState.OFF, None)


def auto_activate(db: Session, tenant_id: str, env: str) -> bool:
    row = db.scalar(select(ShelfSetting).where(ShelfSetting.tenant_id == tenant_id, ShelfSetting.environment == env)
                    .order_by(ShelfSetting.position.desc()).limit(1))
    return bool(row and row.auto_activate)


def _position(db: Session, model: type, tenant_id: str) -> int:
    return db.scalar(select(func.count()).select_from(model).where(model.tenant_id == tenant_id)) or 0


def _record(db: Session, tenant_id: str, env: str, carrier: str, product: str, unit_id: str | None, state: str,
            mode: str, approved_by: str | None, note: str) -> ProductActivation:
    row = ProductActivation(tenant_id=tenant_id, position=_position(db, ProductActivation, tenant_id),
                            environment=env, carrier_code=carrier, carrier_product_code=product,
                            business_unit_id=unit_id, state=state, mode=mode, approved_by=approved_by,
                            note=note[:300])
    db.add(row)
    db.flush()
    audit.record(db, tenant_id=tenant_id, action="annx.shelf.changed", entity_type="product_activation",
                 entity_id=row.id, payload={"environment": env, "carrier": carrier, "product": product,
                                            "business_unit_id": unit_id, "state": state, "mode": mode,
                                            "note": row.note},
                 actor_id=approved_by, actor_kind="user" if approved_by else "system")
    where = "firm-wide" if unit_id is None else "for a business unit"
    notifications.change_alert(db, tenant_id, "product_change", f"{carrier} {product} switched {state} {where} ({env})",
                               row.note or "Product shelf change.", approved_by)
    return row


def apply_automatic(db: Session, tenant_id: str, distributor_code: str, env: str) -> int:
    """PD-17: with automatic activation on, an available product that the firm has never set is switched on
    firm-wide by the system. A product the firm switched off stays off."""
    if not auto_activate(db, tenant_id, env):
        return 0
    settings = current_settings(db, tenant_id, env)
    added = 0
    for (carrier, product) in available_products(db, distributor_code, env):
        if None not in settings.get((carrier, product), {}):
            _record(db, tenant_id, env, carrier, product, None, ShelfState.ON, ActivationMode.AUTOMATIC, None,
                    "switched on automatically: available from the carrier")
            added += 1
    return added


def set_auto_activate(db: Session, p: AnnxPrincipal, env: str, enabled: bool) -> bool:
    _environment(env)
    if p.units_for("shelf.manage") is not None:
        raise PermissionDenied("automatic activation applies to the whole firm; this needs 'shelf.manage' across all "
                               "business units")
    if auto_activate(db, p.tenant_id, env) == enabled:
        raise ConflictError(f"automatic activation is already {'on' if enabled else 'off'} in {env}")
    db.add(ShelfSetting(tenant_id=p.tenant_id, position=_position(db, ShelfSetting, p.tenant_id), environment=env,
                        auto_activate=enabled, changed_by=p.user_id or None))
    db.flush()
    audit.record(db, tenant_id=p.tenant_id, action="annx.shelf.auto_activate", entity_type="shelf_setting",
                 entity_id=env, payload={"environment": env, "auto_activate": enabled},
                 actor_id=p.user_id or None, actor_kind="user" if p.user_id else "system")
    apply_automatic(db, p.tenant_id, p.partner_code, env)
    return enabled


def set_activation(db: Session, p: AnnxPrincipal, env: str, carrier: str, product: str, unit_id: str | None,
                   state: str, note: str = "") -> ProductActivation:
    """Switch a product on or off (US-13): records approval date and user (BR-SHF-02)."""
    _environment(env)
    if state not in ShelfState.__members__.values():
        raise ValidationFailed(f"unknown state {state!r}")
    if unit_id is None:
        if state == ShelfState.INHERIT:
            raise ValidationFailed("the firm-wide setting is on or off")
        if p.units_for("shelf.manage") is not None:
            raise PermissionDenied("a firm-wide change needs 'shelf.manage' across all business units")
    else:
        if db.scalar(select(BusinessUnit.id).where(BusinessUnit.tenant_id == p.tenant_id,
                                                   BusinessUnit.id == unit_id)) is None:
            raise ValidationFailed("unknown business unit")
        if not p.can("shelf.manage", unit_id):
            raise PermissionDenied("you cannot manage the shelf for this business unit")
    settings = current_settings(db, p.tenant_id, env).get((carrier, product), {})
    current = settings.get(unit_id)
    if (current.state if current else (ShelfState.OFF if unit_id is None else ShelfState.INHERIT)) == state:
        raise ConflictError(f"already {state}")
    if state == ShelfState.ON and (carrier, product) not in available_products(db, p.partner_code, env):
        raise ConflictError(f"{carrier} {product} is not available to your firm in {env}; the carrier must activate "
                            "it for your selling agreement first")
    return _record(db, p.tenant_id, env, carrier, product, unit_id, state, ActivationMode.MANUAL, p.user_id or None,
                   note)


# ---------------------------------------------------------------------------- views


@dataclass
class ShelfEntry:
    carrier_code: str
    carrier_name: str
    carrier_product_code: str
    name: str
    product_type: str
    version: str | None
    carrier_available: bool
    firm: ProductActivation | None
    units: list[ProductActivation] = field(default_factory=list)


def shelf(db: Session, p: AnnxPrincipal, env: str) -> list[ShelfEntry]:
    _environment(env)
    apply_automatic(db, p.tenant_id, p.partner_code, env)
    avail = available_products(db, p.partner_code, env)
    settings = current_settings(db, p.tenant_id, env)
    out = []
    for key in sorted(set(avail) | set(settings)):
        a, s = avail.get(key), settings.get(key, {})
        prof = a.profile if a else _any_profile(db, *key)
        out.append(ShelfEntry(
            carrier_code=key[0], carrier_name=a.carrier_name if a else key[0], carrier_product_code=key[1],
            name=prof.name if prof else key[1], product_type=prof.product_type if prof else "",
            version=a.profile.version if a else None, carrier_available=a is not None, firm=s.get(None),
            units=[r for u, r in s.items() if u is not None and r.state != ShelfState.INHERIT]))
    return out


def _any_profile(db: Session, carrier: str, product: str) -> ProductProfile | None:
    return db.scalar(select(ProductProfile).join(PartnerProfile, PartnerProfile.tenant_id == ProductProfile.tenant_id)
                     .where(PartnerProfile.partner_code == carrier, ProductProfile.carrier_product_code == product)
                     .order_by(ProductProfile.created_at.desc()).limit(1))


def history(db: Session, tenant_id: str, env: str | None = None, carrier: str | None = None,
            product: str | None = None) -> list[ProductActivation]:
    q = select(ProductActivation).where(ProductActivation.tenant_id == tenant_id)
    if env:
        q = q.where(ProductActivation.environment == env)
    if carrier:
        q = q.where(ProductActivation.carrier_code == carrier)
    if product:
        q = q.where(ProductActivation.carrier_product_code == product)
    return list(db.scalars(q.order_by(ProductActivation.position.desc())))


def user_names(db: Session, tenant_id: str, ids: set[str | None]) -> dict[str, str]:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return dict(db.execute(select(User.id, User.name).where(User.tenant_id == tenant_id, User.id.in_(ids))).all())


def unit_names(db: Session, tenant_id: str) -> dict[str, str]:
    q = select(BusinessUnit.id, BusinessUnit.name).where(BusinessUnit.tenant_id == tenant_id)
    return dict(db.execute(q).all())


# ---------------------------------------------------------------------------- product selection (US-04, BR-TXN-01)


@dataclass
class Candidate:
    available: Available
    reasons: list[str]


def selection(db: Session, p: AnnxPrincipal, *, env: str, state: str, transaction_type: str,
              unit_id: str | None = None, carrier: str | None = None, on: date | None = None) -> list[Candidate]:
    """Every product available from carriers, each with the reasons it cannot be offered (none = offered):
    (a) switched on for the environment and the rep's business unit, (b) the carrier profile allows the state and
    transaction type, (c) the firm's restrictions in force allow it (BR-TXN-01)."""
    _environment(env)
    if state not in US_STATES:
        raise ValidationFailed(f"unknown state {state!r}")
    if transaction_type not in restrictions.TRANSACTION_TYPES:
        raise ValidationFailed(f"unknown transaction type {transaction_type!r}")
    unit_id = unit_id or p.home_unit_id
    if unit_id is None:
        raise ValidationFailed("choose a business unit (you have no home business unit)")
    if not any(p.can(a, unit_id) for a in SELECTION_ACTIONS):
        raise PermissionDenied("you cannot select products for this business unit")
    on = on or utcnow().date()
    apply_automatic(db, p.tenant_id, p.partner_code, env)
    settings = current_settings(db, p.tenant_id, env)
    parents = _parents(db, p.tenant_id)
    unit_name = unit_names(db, p.tenant_id).get(unit_id, "this business unit")
    out = []
    for key, a in sorted(available_products(db, p.partner_code, env).items()):
        if carrier and key[0] != carrier:
            continue
        reasons = []
        shelf_state, _ = state_for_unit(settings.get(key, {}), unit_id, parents)
        if shelf_state != ShelfState.ON:
            reasons.append(f"not switched on for {unit_name} in {env}")
        definition = a.profile.definition or {}
        if state not in definition.get("states_available", []):
            reasons.append(f"the carrier does not offer it in {state}")
        # PD-19: the synthetic profile format carries no transaction types; both MVP types are allowed unless listed
        if transaction_type not in definition.get("transaction_types", restrictions.TRANSACTION_TYPES):
            reasons.append(f"the carrier does not allow {transaction_type.replace('_', ' ')}")
        rules = restrictions.effective(db, p.tenant_id, key[0], key[1], on)
        facts = {"state": state, "transaction_type": transaction_type}
        reasons += [v.message for v in restrictions.check(rules, facts)]
        out.append(Candidate(a, reasons))
    return out
