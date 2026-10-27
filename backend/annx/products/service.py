"""Carrier product onboarding (SPEC §3.4, §3.5; LA-PRD-01…09; US-11, US-12).

upload → parse → validate → deploy and bind → activate now or on a date → promote. A product profile becomes Active
only when a linked distributor profile is Active, so a scheduled activation can wait indefinitely (BR-PRD-02).

Processing runs inside the upload request in this prototype (SPEC §7 puts it in a worker); every intermediate status
is still recorded in the status history.
"""

import hashlib
import json
from datetime import date

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal
from annx.organization.models import PartnerProfile
from annx.products.message_format import ProfileMessageIn
from annx.products.models import (
    NEXT_ENVIRONMENT,
    DistributorProfile,
    Environment,
    MessageStatus,
    ProductProfile,
    ProfileLink,
    ProfileMessage,
    ProfileStatus,
    StatusHistory,
)
from annx.products.validation import validate_distributor_profile, validate_product_profile
from app.core.db import get_scoped, utcnow
from app.core.errors import ConflictError, ValidationFailed
from app.modules.audit import service as audit

S = ProfileStatus
UPLOAD_ENVIRONMENT = Environment.TEST  # carriers load into test and promote onward [Derived]
DEPLOYED = {S.READY, S.SCHEDULED, S.ACTIVE}
MAX_FILE_BYTES = 2 * 1024 * 1024


def today() -> date:
    return utcnow().date()


def _history(db: Session, tenant_id: str, subject_type: str, subject_id: str, old: str | None, new: str,
             actor_id: str | None, note: str = "") -> None:
    position = db.scalar(select(func.count()).select_from(StatusHistory).where(
        StatusHistory.tenant_id == tenant_id, StatusHistory.subject_id == subject_id)) or 0
    db.add(StatusHistory(tenant_id=tenant_id, subject_type=subject_type, subject_id=subject_id, position=position,
                         from_status=old, to_status=new, actor_id=actor_id or None, note=note[:300]))
    db.flush()


def _move(db: Session, p: AnnxPrincipal, obj: ProductProfile | DistributorProfile | ProfileMessage, new: str,
          note: str = "") -> None:
    kind = {ProductProfile: "product_profile", DistributorProfile: "distributor_profile",
            ProfileMessage: "message"}[type(obj)]
    _history(db, obj.tenant_id, kind, obj.id, obj.status, new, p.user_id, note)
    obj.status = new


def _audit(db: Session, p: AnnxPrincipal, action: str, entity_type: str, entity_id: str, payload: dict) -> None:
    audit.record(db, tenant_id=p.tenant_id, action=action, entity_type=entity_type, entity_id=entity_id,
                 payload=payload, actor_id=p.user_id or None, actor_kind="user" if p.user_id else "system")


# ---------------------------------------------------------------------------- upload and processing


def process_message(db: Session, p: AnnxPrincipal, filename: str, raw: bytes) -> ProfileMessage:
    if len(raw) > MAX_FILE_BYTES:
        raise ValidationFailed("profile message is larger than 2 MB")
    text = raw.decode("utf-8", errors="replace")
    msg = ProfileMessage(tenant_id=p.tenant_id, filename=filename[:255] or "message.json", status=MessageStatus.NEW,
                         content=text, sha256=hashlib.sha256(raw).hexdigest(), uploaded_by=p.user_id)
    db.add(msg)
    db.flush()
    _history(db, p.tenant_id, "message", msg.id, None, MessageStatus.NEW, p.user_id, "uploaded")
    _move(db, p, msg, MessageStatus.IN_PROCESS)

    parsed, failure = _parse(text, p)
    if failure:
        msg.errors = failure
        _move(db, p, msg, MessageStatus.FAILED, failure[0]["message"])
        msg.summary = {"distributor_profiles": 0, "product_profiles": 0, "valid": 0, "invalid": 0}
        db.flush()
        _audit(db, p, "annx.profile_message.failed", "profile_message", msg.id,
               {"filename": msg.filename, "sha256": msg.sha256, "errors": failure})
        return msg

    msg.environment = parsed.environment
    distributor_codes = set(db.scalars(select(PartnerProfile.partner_code)
                                       .where(PartnerProfile.partner_type == "distributor")))
    valid = invalid = 0
    deployed_dist: dict[str, DistributorProfile] = {}
    for d in parsed.distributor_profiles:
        prof = DistributorProfile(tenant_id=p.tenant_id, message_id=msg.id, environment=parsed.environment,
                                  code=d.code, version=d.version, name=d.name,
                                  distributor_partner_code=d.distributor_partner_code, status=S.NEW)
        db.add(prof)
        db.flush()
        _history(db, p.tenant_id, "distributor_profile", prof.id, None, S.NEW, p.user_id, f"from {msg.filename}")
        _move(db, p, prof, S.VALIDATION_IN_PROCESS)
        errors = validate_distributor_profile(d, distributor_codes)
        if _version_taken(db, DistributorProfile, p.tenant_id, parsed.environment, d.code, d.version, prof.id):
            errors.append({"field": "version", "message": f"version {d.version} of {d.code} already exists [Derived]"})
        if _finish_validation(db, p, prof, errors):
            deployed_dist[d.code] = prof
            valid += 1
        else:
            invalid += 1

    for pp in parsed.product_profiles:
        prof = ProductProfile(tenant_id=p.tenant_id, message_id=msg.id, environment=parsed.environment,
                              carrier_product_code=pp.carrier_product_code, version=pp.version, name=pp.name,
                              product_type=pp.product_type, status=S.NEW,
                              definition=pp.model_dump(exclude={"carrier_product_code", "version", "name",
                                                                "product_type", "distributor_profiles"}))
        db.add(prof)
        db.flush()
        _history(db, p.tenant_id, "product_profile", prof.id, None, S.NEW, p.user_id, f"from {msg.filename}")
        _move(db, p, prof, S.VALIDATION_IN_PROCESS)
        linkable = {**_existing_linkable(db, p.tenant_id, parsed.environment), **deployed_dist}
        errors = validate_product_profile(pp, set(linkable))
        if _version_taken(db, ProductProfile, p.tenant_id, parsed.environment, pp.carrier_product_code, pp.version,
                          prof.id):
            errors.append({"field": "version", "message":
                           f"version {pp.version} of {pp.carrier_product_code} already exists [Derived]"})
        if _finish_validation(db, p, prof, errors):
            for code in pp.distributor_profiles:  # 2.4 deploy and bind
                db.add(ProfileLink(tenant_id=p.tenant_id, product_profile_id=prof.id,
                                   distributor_profile_id=linkable[code].id))
            valid += 1
        else:
            invalid += 1

    msg.summary = {"distributor_profiles": len(parsed.distributor_profiles),
                   "product_profiles": len(parsed.product_profiles), "valid": valid, "invalid": invalid}
    _move(db, p, msg, MessageStatus.ACCEPTED, f"{valid} valid, {invalid} invalid")
    db.flush()
    _audit(db, p, "annx.profile_message.accepted", "profile_message", msg.id,
           {"filename": msg.filename, "sha256": msg.sha256, "environment": msg.environment, **msg.summary})
    return msg


def _parse(text: str, p: AnnxPrincipal) -> tuple[ProfileMessageIn | None, list[dict]]:
    """Message-level checks. A message that cannot be read at all is Failed (prototype default PD-13)."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return None, [{"field": "", "message": f"file is not valid JSON (line {exc.lineno}, column {exc.colno})"}]
    try:
        parsed = ProfileMessageIn.model_validate(data)
    except ValidationError as exc:
        return None, [{"field": ".".join(str(x) for x in e["loc"]), "message": e["msg"]} for e in exc.errors()[:50]]
    if parsed.carrier_code != p.partner_code:
        return None, [{"field": "carrier_code",
                       "message": f"carrier code {parsed.carrier_code!r} does not match your partner code"}]
    if parsed.environment != UPLOAD_ENVIRONMENT:
        return None, [{"field": "environment", "message": "messages are loaded into test and promoted onward"}]
    if not parsed.distributor_profiles and not parsed.product_profiles:
        return None, [{"field": "", "message": "message contains no profiles"}]
    return parsed, []


def _finish_validation(db: Session, p: AnnxPrincipal, prof: ProductProfile | DistributorProfile,
                       errors: list[dict]) -> bool:
    prof.validation_errors = errors
    if errors:
        _move(db, p, prof, S.INVALID, f"{len(errors)} error(s)")
        return False
    _move(db, p, prof, S.VALID)
    _move(db, p, prof, S.DEPLOYING)
    _move(db, p, prof, S.READY, "deployed")
    return True


def _version_taken(db: Session, model: type, tenant_id: str, env: str, code: str, version: str, own_id: str) -> bool:
    code_col = model.carrier_product_code if model is ProductProfile else model.code
    return db.scalar(select(model.id).where(
        model.tenant_id == tenant_id, model.environment == env, code_col == code, model.version == version,
        model.status != S.INVALID, model.id != own_id).limit(1)) is not None


def _existing_linkable(db: Session, tenant_id: str, env: str) -> dict[str, DistributorProfile]:
    """Deployed distributor profiles already in the environment (latest by creation per code)."""
    out: dict[str, DistributorProfile] = {}
    for d in db.scalars(select(DistributorProfile).where(
            DistributorProfile.tenant_id == tenant_id, DistributorProfile.environment == env,
            DistributorProfile.status.in_([s.value for s in DEPLOYED])).order_by(DistributorProfile.created_at)):
        out[d.code] = d
    return out


# ---------------------------------------------------------------------------- activation


def linked_distributors(db: Session, product: ProductProfile) -> list[DistributorProfile]:
    return list(db.scalars(
        select(DistributorProfile).join(ProfileLink, ProfileLink.distributor_profile_id == DistributorProfile.id)
        .where(ProfileLink.tenant_id == product.tenant_id, ProfileLink.product_profile_id == product.id)
        .order_by(DistributorProfile.code)))


def blocking_profiles(db: Session, product: ProductProfile) -> list[DistributorProfile]:
    """US-12: for a product that is not active, the linked distributor profiles that are not active."""
    if product.status not in (S.READY, S.SCHEDULED):
        return []
    linked = linked_distributors(db, product)
    if any(d.status == S.ACTIVE for d in linked):
        return []
    return linked


def apply_schedule(db: Session, tenant_id: str, on: date | None = None, actor: AnnxPrincipal | None = None) -> int:
    """Activate scheduled products whose date has arrived and that have an active linked distributor profile."""
    on = on or today()
    activated = 0
    for prod in db.scalars(select(ProductProfile).where(ProductProfile.tenant_id == tenant_id,
                                                        ProductProfile.status == S.SCHEDULED)):
        if prod.scheduled_activation and prod.scheduled_activation <= on and \
                any(d.status == S.ACTIVE for d in linked_distributors(db, prod)):
            _history(db, tenant_id, "product_profile", prod.id, prod.status, S.ACTIVE,
                     actor.user_id if actor else None, "date reached, linked profile active")
            prod.status = S.ACTIVE
            prod.activated_at = utcnow()
            audit.record(db, tenant_id=tenant_id, action="annx.product_profile.activated",
                         entity_type="product_profile",
                         entity_id=prod.id, payload={"code": prod.carrier_product_code, "version": prod.version,
                                                     "environment": prod.environment, "reason": "schedule"},
                         actor_kind="system")
            activated += 1
    db.flush()
    return activated


def activate_product(db: Session, p: AnnxPrincipal, product_id: str, on_date: date | None,
                     now: date | None = None) -> ProductProfile:
    """Activate now (no date or a past date) or on a future date. Without an active linked distributor profile the
    product waits as Scheduled and the blocking profiles are reported (BR-PRD-02, US-12) [Derived for "now"]."""
    now = now or today()
    prod = get_scoped(db, ProductProfile, product_id, p.tenant_id)
    if prod.status not in (S.READY, S.SCHEDULED):
        raise ConflictError(f"a {prod.status} product profile cannot be activated")
    when = on_date or now
    prod.scheduled_activation = when
    has_active_link = any(d.status == S.ACTIVE for d in linked_distributors(db, prod))
    if when <= now and has_active_link:
        _move(db, p, prod, S.ACTIVE, "activated")
        prod.activated_at, prod.activated_by = utcnow(), p.user_id
    else:
        note = (f"scheduled for {when.isoformat()}" if when > now
                else "waiting for an active linked distributor profile")
        if prod.status != S.SCHEDULED or prod.scheduled_activation != when:
            _move(db, p, prod, S.SCHEDULED, note)
    db.flush()
    _audit(db, p, "annx.product_profile.activation_requested", "product_profile", prod.id,
           {"code": prod.carrier_product_code, "version": prod.version, "environment": prod.environment,
            "activation_date": when.isoformat(), "result": prod.status})
    return prod


def retire_product(db: Session, p: AnnxPrincipal, product_id: str) -> ProductProfile:
    prod = get_scoped(db, ProductProfile, product_id, p.tenant_id)
    if prod.status not in DEPLOYED:
        raise ConflictError(f"a {prod.status} product profile cannot be retired")
    _move(db, p, prod, S.INACTIVE, "retired")
    db.flush()
    _audit(db, p, "annx.product_profile.retired", "product_profile", prod.id,
           {"code": prod.carrier_product_code, "version": prod.version, "environment": prod.environment})
    return prod


def activate_distributor(db: Session, p: AnnxPrincipal, profile_id: str, now: date | None = None) -> DistributorProfile:
    prof = get_scoped(db, DistributorProfile, profile_id, p.tenant_id)
    if prof.status != S.READY:
        raise ConflictError(f"a {prof.status} distributor profile cannot be activated")
    _move(db, p, prof, S.ACTIVE, "activated")
    prof.activated_at, prof.activated_by = utcnow(), p.user_id
    db.flush()
    _audit(db, p, "annx.distributor_profile.activated", "distributor_profile", prof.id,
           {"code": prof.code, "version": prof.version, "environment": prof.environment})
    apply_schedule(db, p.tenant_id, now, actor=p)  # products waiting on this profile may now activate
    return prof


def deactivate_distributor(db: Session, p: AnnxPrincipal, profile_id: str) -> DistributorProfile:
    """Unlink: the profile becomes Inactive; active products left without an active linked profile become Inactive."""
    prof = get_scoped(db, DistributorProfile, profile_id, p.tenant_id)
    if prof.status != S.ACTIVE:
        raise ConflictError(f"a {prof.status} distributor profile cannot be deactivated")
    _move(db, p, prof, S.INACTIVE, "deactivated")
    db.flush()
    affected = []
    for prod_id in db.scalars(select(ProfileLink.product_profile_id).where(
            ProfileLink.tenant_id == p.tenant_id, ProfileLink.distributor_profile_id == prof.id)):
        prod = get_scoped(db, ProductProfile, prod_id, p.tenant_id)
        if prod.status == S.ACTIVE and not any(d.status == S.ACTIVE for d in linked_distributors(db, prod)):
            _move(db, p, prod, S.INACTIVE, f"unlinked: distributor profile {prof.code} deactivated")
            affected.append(prod.carrier_product_code)
    db.flush()
    _audit(db, p, "annx.distributor_profile.deactivated", "distributor_profile", prof.id,
           {"code": prof.code, "version": prof.version, "products_inactivated": affected})
    return prof


# ---------------------------------------------------------------------------- promotion


def promote_product(db: Session, p: AnnxPrincipal, product_id: str) -> ProductProfile:
    """Copy a deployed product profile, and the distributor profiles it binds to, into the next environment as Ready.
    It is then activated separately there (compare US-13) [Derived]."""
    prod = get_scoped(db, ProductProfile, product_id, p.tenant_id)
    if prod.status not in DEPLOYED:
        raise ConflictError(f"a {prod.status} product profile cannot be promoted")
    target = NEXT_ENVIRONMENT.get(Environment(prod.environment))
    if target is None:
        raise ConflictError("production is the last environment")
    if _version_taken(db, ProductProfile, p.tenant_id, target, prod.carrier_product_code, prod.version, ""):
        raise ConflictError(f"version {prod.version} of {prod.carrier_product_code} is already in {target}")
    in_target = _existing_linkable(db, p.tenant_id, target)
    copies = []
    for d in linked_distributors(db, prod):
        existing = in_target.get(d.code)
        if existing is None or existing.version != d.version:
            existing = DistributorProfile(tenant_id=p.tenant_id, environment=target, code=d.code, version=d.version,
                                          name=d.name, distributor_partner_code=d.distributor_partner_code,
                                          status=S.READY, promoted_from_id=d.id)
            db.add(existing)
            db.flush()
            _history(db, p.tenant_id, "distributor_profile", existing.id, None, S.READY, p.user_id,
                     f"promoted from {d.environment}")
        copies.append(existing)
    new = ProductProfile(tenant_id=p.tenant_id, environment=target, carrier_product_code=prod.carrier_product_code,
                         version=prod.version, name=prod.name, product_type=prod.product_type,
                         definition=prod.definition, status=S.READY, promoted_from_id=prod.id)
    db.add(new)
    db.flush()
    _history(db, p.tenant_id, "product_profile", new.id, None, S.READY, p.user_id, f"promoted from {prod.environment}")
    for d in copies:
        db.add(ProfileLink(tenant_id=p.tenant_id, product_profile_id=new.id, distributor_profile_id=d.id))
    db.flush()
    _audit(db, p, "annx.product_profile.promoted", "product_profile", new.id,
           {"code": prod.carrier_product_code, "version": prod.version, "from": prod.environment, "to": target,
            "source_id": prod.id})
    return new


# ---------------------------------------------------------------------------- reads


def history(db: Session, tenant_id: str, subject_id: str) -> list[StatusHistory]:
    return list(db.scalars(select(StatusHistory).where(StatusHistory.tenant_id == tenant_id,
                                                       StatusHistory.subject_id == subject_id)
                           .order_by(StatusHistory.position)))


def messages(db: Session, tenant_id: str) -> list[ProfileMessage]:
    return list(db.scalars(select(ProfileMessage).where(ProfileMessage.tenant_id == tenant_id)
                           .order_by(ProfileMessage.created_at.desc())))


def message_profiles(db: Session, msg: ProfileMessage) -> tuple[list[DistributorProfile], list[ProductProfile]]:
    dist = list(db.scalars(select(DistributorProfile).where(DistributorProfile.tenant_id == msg.tenant_id,
                                                            DistributorProfile.message_id == msg.id)))
    prods = list(db.scalars(select(ProductProfile).where(ProductProfile.tenant_id == msg.tenant_id,
                                                         ProductProfile.message_id == msg.id)))
    return dist, prods


def product_profiles(db: Session, tenant_id: str, environment: str | None = None,
                     status: str | None = None) -> list[ProductProfile]:
    q = select(ProductProfile).where(ProductProfile.tenant_id == tenant_id)
    if environment:
        q = q.where(ProductProfile.environment == environment)
    if status:
        q = q.where(ProductProfile.status == status)
    return list(db.scalars(q.order_by(ProductProfile.environment, ProductProfile.carrier_product_code,
                                      ProductProfile.created_at)))


def distributor_profiles(db: Session, tenant_id: str, environment: str | None = None) -> list[DistributorProfile]:
    q = select(DistributorProfile).where(DistributorProfile.tenant_id == tenant_id)
    if environment:
        q = q.where(DistributorProfile.environment == environment)
    return list(db.scalars(q.order_by(DistributorProfile.environment, DistributorProfile.code,
                                      DistributorProfile.created_at)))
