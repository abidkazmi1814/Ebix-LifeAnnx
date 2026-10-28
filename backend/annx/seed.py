"""Synthetic Annx seed data. Every company, person and identifier is fictional.

Development API keys are fixed (annx_dev_<persona>) so the web app, tests and README can use them; they exist only
in the Annx development database. Running the seed twice changes nothing; running it after a new migration adds only
what is missing.
"""

from dataclasses import dataclass, field
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal, load_principal
from annx.organization import service as org
from annx.organization.catalog import ROLE_TEMPLATES
from annx.organization.models import BusinessUnit, PartnerProfile, PartnerType, Role, UserProfile, UserRole
from annx.platform import access
from annx.platform.access import Business
from annx.platform.seed import seed_platform
from annx.products import service as products
from annx.products.models import ProfileMessage
from annx.products.validation import US_STATES
from annx.review import service as review
from annx.shelf import restrictions
from annx.shelf import service as shelf
from annx.shelf.models import ProductActivation, Restriction
from annx.suitability import service as suitability
from annx.suitability.models import QuestionGroup
from annx.transactions import service as transactions
from annx.transactions.models import Transaction
from annx.validation import pdf
from annx.validation import service as validation
from annx.validation.models import ValidationRun
from app.core.db import utcnow
from app.modules.audit import service as audit
from app.modules.identity import service as identity
from app.modules.identity.models import Tenant, User
from app.modules.identity.permissions import Role as LifeAnnxRole
from app.modules.identity.service import principal_for


@dataclass(frozen=True)
class SeedUser:
    key: str
    email: str
    name: str
    persona: str
    lifeannx_role: LifeAnnxRole  # required by the reused LifeAnnx users table; Annx authorizes by Annx roles
    roles: tuple[str, ...]  # Annx role template names
    unit: str | None  # business-unit code where the roles apply (None = all units); also the home unit
    home: str | None = None  # home unit when different from `unit`


@dataclass(frozen=True)
class SeedPartner:
    slug: str
    name: str
    partner_type: PartnerType
    partner_code: str
    units: tuple[tuple[str, str, str | None], ...]  # (code, name, parent code); the first is the top unit
    users: tuple[SeedUser, ...] = ()


A, R, CM, ADM = LifeAnnxRole.ADVISOR, LifeAnnxRole.REVIEWER, LifeAnnxRole.CASE_MANAGER, LifeAnnxRole.ADMIN

PARTNERS = [
    SeedPartner(
        "annx-summit", "Summit Ridge Securities (fictional broker-dealer)", PartnerType.DISTRIBUTOR, "SRS01",
        (("SRS", "Summit Ridge Securities", None), ("EAST", "Eastern Region", "SRS"), ("BOS", "Boston Branch", "EAST"),
         ("NYC", "New York Branch", "EAST"), ("WEST", "Western Region", "SRS"), ("DEN", "Denver Branch", "WEST")),
        (
            SeedUser("annx_dev_rep", "alex.rivera@srs.example", "Alex Rivera", "Sales rep", A, ("Sales rep",), "BOS"),
            SeedUser("annx_dev_rep2", "jordan.lee@srs.example", "Jordan Lee", "Sales rep", A, ("Sales rep",), "DEN"),
            SeedUser("annx_dev_reviewer", "morgan.chen@srs.example", "Morgan Chen", "Reviewer", R, ("Reviewer",),
                     None, "SRS"),
            SeedUser("annx_dev_firm_admin", "sam.okafor@srs.example", "Sam Okafor", "Firm administrator", ADM,
                     ("Firm administrator",), None, "SRS"),
            SeedUser("annx_dev_product_admin", "taylor.brooks@srs.example", "Taylor Brooks",
                     "Distributor product administrator", ADM, ("Distributor product administrator",), None, "SRS"),
            SeedUser("annx_dev_compliance", "casey.nguyen@srs.example", "Casey Nguyen", "Compliance administrator",
                     ADM, ("Compliance administrator",), None, "SRS"),
            SeedUser("annx_dev_ops", "riley.adams@srs.example", "Riley Adams", "Operations analyst", CM,
                     ("Operations analyst",), "EAST"),
            SeedUser("annx_dev_auditor", "drew.patel@srs.example", "Drew Patel", "Auditor", R, ("Auditor",),
                     None, "SRS"),
        ),
    ),
    SeedPartner(
        "annx-carrier", "Example Annuity Company (fictional carrier)", PartnerType.CARRIER, "EAC01",
        (("EAC", "Example Annuity Company", None), ("APT", "Annuity Product Team", "EAC")),
        (
            SeedUser("annx_dev_carrier_analyst", "jamie.ortiz@eac.example", "Jamie Ortiz",
                     "Carrier product and implementation analyst", ADM,
                     ("Carrier product analyst", "Carrier administrator"), None, "APT"),
            SeedUser("annx_dev_forms_admin", "avery.kim@eac.example", "Avery Kim", "Carrier forms administrator", ADM,
                     ("Carrier forms administrator",), None, "APT"),
        ),
    ),
    SeedPartner(
        "annx-platform", "LifeAnnx Platform Operations (fictional)", PartnerType.PLATFORM, "LAX00",
        (("LAX", "LifeAnnx Platform Operations", None),),
        (
            SeedUser("annx_dev_operator", "quinn.harper@lifeannx.example", "Quinn Harper", "Platform operator", ADM,
                     ("Platform operator",), None, "LAX"),
        ),
    ),
    SeedPartner(
        "annx-harbor", "Harborview Financial (fictional bank distributor)", PartnerType.DISTRIBUTOR, "HVF01",
        (("HVF", "Harborview Financial", None), ("MAIN", "Main Street Branch", "HVF")),
        (
            SeedUser("annx_dev_harbor_rep", "pat.morgan@hvf.example", "Pat Morgan", "Sales rep", A, ("Sales rep",),
                     "MAIN"),
            SeedUser("annx_dev_harbor_admin", "jesse.lane@hvf.example", "Jesse Lane", "Firm administrator", ADM,
                     ("Firm administrator",), None, "HVF"),
        ),
    ),
]


@dataclass
class SeedResult:
    tenants: dict[str, Tenant] = field(default_factory=dict)
    users: dict[str, User] = field(default_factory=dict)  # by dev key
    units: dict[str, BusinessUnit] = field(default_factory=dict)  # by "<partner_code>:<unit code>"
    created: bool = False


def _system(tenant_id: str, partner_type: str, code: str) -> AnnxPrincipal:
    return AnnxPrincipal(tenant_id=tenant_id, user_id="", name="seed", partner_type=partner_type, partner_code=code)


SAMPLES = Path(__file__).parent / "samples"


def seed_all(db: Session) -> SeedResult:
    result = _seed_partners(db)
    _seed_products(db, result)
    _seed_shelf(db, result)
    _seed_restrictions(db, result)
    _seed_suitability(db, result)
    _seed_transactions(db, result)
    _seed_validation(db, result)
    _seed_review(db, result)
    seed_platform(db, result.users, result.tenants["annx-summit"].id)  # LifeAnnx life business (plan U1)
    return result


def _seed_products(db: Session, result: SeedResult) -> None:
    """Carrier onboarding demo: load the sample message as the carrier analyst, activate the Summit selling agreement
    and three products. The Bank Edition product binds only to Harborview's agreement, which stays Ready, so it waits
    as Scheduled and shows its blocking profile (US-12)."""
    carrier = result.tenants["annx-carrier"]
    if db.scalar(select(ProfileMessage.id).where(ProfileMessage.tenant_id == carrier.id).limit(1)):
        return
    analyst = load_principal(db, principal_for(result.users["annx_dev_carrier_analyst"]))
    path = SAMPLES / "profile_message_eac_2026.json"
    msg = products.process_message(db, analyst, path.name, path.read_bytes())
    dist, prods = products.message_profiles(db, msg)
    by_code = {d.code: d for d in dist}
    products.activate_distributor(db, analyst, by_code["DP-SRS"].id)
    for prod in prods:
        products.activate_product(db, analyst, prod.id, None)
    result.created = True


def _seed_shelf(db: Session, result: SeedResult) -> None:
    """Summit's product administrator puts the three available products on the test shelf firm-wide and keeps
    Steady Rate 5 off for the Denver branch (a business-unit setting, PD-16)."""
    summit = result.tenants["annx-summit"]
    if db.scalar(select(ProductActivation.id).where(ProductActivation.tenant_id == summit.id).limit(1)):
        return
    admin = load_principal(db, principal_for(result.users["annx_dev_product_admin"]))
    for product in ("EAC-FIA-7", "EAC-FIA-10", "EAC-MYGA-5"):
        shelf.set_activation(db, admin, "test", "EAC01", product, None, "on", "selling agreement signed")
    shelf.set_activation(db, admin, "test", "EAC01", "EAC-MYGA-5", result.units["SRS01:DEN"].id, "off",
                         "Denver branch not appointed for MYGA products")
    result.created = True


def _seed_restrictions(db: Session, result: SeedResult) -> None:
    """Summit's compliance administrator sets one restriction at every level, and schedules a change."""
    summit = result.tenants["annx-summit"]
    if db.scalar(select(Restriction.id).where(Restriction.tenant_id == summit.id).limit(1)):
        return
    officer = load_principal(db, principal_for(result.users["annx_dev_compliance"]))
    today = utcnow().date()
    age = restrictions.create(db, officer, name="Firm maximum owner age", level="cross_product",
                              restriction_type="ages", values={"party": "owner", "max": 85}, effective_date=today,
                              note="firm policy")
    restrictions.change(db, officer, age.series_id, values={"party": "owner", "max": 80},
                        effective_date=today + timedelta(days=30), note="policy update approved by the committee")
    restrictions.create(db, officer, name="Qualified plans offered with EAC", level="carrier",
                        restriction_type="plan", target_carrier_code="EAC01",
                        values={"allowed": ["non_qualified", "traditional_ira", "roth_ira"]}, effective_date=today)
    restrictions.create(db, officer, name="Horizon Index 10 owner age", level="product", restriction_type="ages",
                        target_carrier_code="EAC01", target_product_code="EAC-FIA-10",
                        values={"party": "owner", "max": 75}, effective_date=today,
                        note="10-year surrender period")
    restrictions.create(db, officer, name="Steady Rate 5 is single premium", level="availability",
                        restriction_type="availability", target_carrier_code="EAC01", target_product_code="EAC-MYGA-5",
                        values={"transaction_types": ["subsequent_premium"], "states": sorted(US_STATES)},
                        effective_date=today)
    restrictions.create(db, officer, name="No new business in Montana", level="availability",
                        restriction_type="availability", values={"transaction_types": ["new_business"],
                                                                 "states": ["MT"]},
                        effective_date=today, note="licensing review")
    result.created = True


def _opt(code: str, label: str, score: int = 0, flag: str = "none") -> dict:
    return {"code": code, "label": label, "score": score, "flag": flag}


def _seed_suitability(db: Session, result: SeedResult) -> None:
    """Summit's compliance administrator sets up one review stop and two scored question groups (US-17), with a
    follow-up question shown only after a "yes" and a question shown only for owners aged 75 or over."""
    summit = result.tenants["annx-summit"]
    if db.scalar(select(QuestionGroup.id).where(QuestionGroup.tenant_id == summit.id).limit(1)):
        return
    officer = load_principal(db, principal_for(result.users["annx_dev_compliance"]))
    suitability.create_stop(db, officer, code="SUITABILITY", name="Principal suitability review",
                            description="Cases routed by suitability score or an AutoFail answer")
    profile = suitability.create_group(db, officer, code="PROFILE", name="Investor profile", threshold=5)
    suitability.create_question(db, officer, group_id=profile.id, code="RISK_TOLERANCE",
                                text="What is the client's risk tolerance?", kind="single_choice", options=[
                                    _opt("conservative", "Conservative", 3), _opt("moderate", "Moderate", 1),
                                    _opt("aggressive", "Aggressive", 0)])
    suitability.create_question(db, officer, group_id=profile.id, code="TIME_HORIZON",
                                text="When might the client need this money?", kind="single_choice", options=[
                                    _opt("under_3", "Within 3 years", 5, "warning"),
                                    _opt("3_to_7", "In 3 to 7 years", 2), _opt("over_7", "After 7 years", 0)])
    suitability.create_question(db, officer, group_id=profile.id, code="LIQUID_SHARE",
                                text="What share of the client's liquid net worth goes into this annuity?",
                                kind="single_choice", options=[
                                    _opt("under_25", "Less than 25%", 0), _opt("25_to_50", "25% to 50%", 2),
                                    _opt("over_50", "More than 50%", 4, "warning")])
    suitability.create_question(db, officer, group_id=profile.id, code="SENIOR_REVIEW",
                                text="Was the product explained with a trusted contact present?",
                                kind="single_choice", display_condition={">=": [{"var": "owner.age"}, 75]},
                                options=[_opt("yes", "Yes"), _opt("no", "No", 2, "warning")])
    replacement = suitability.create_group(db, officer, code="REPLACEMENT", name="Replacement", threshold=2)
    suitability.create_question(db, officer, group_id=replacement.id, code="IS_REPLACEMENT",
                                text="Does this annuity replace an existing annuity or life policy?",
                                kind="single_choice", options=[_opt("no", "No"), _opt("yes", "Yes", 2)])
    suitability.create_question(db, officer, group_id=replacement.id, code="SURRENDER_CHARGE",
                                text="Will the client pay a surrender charge on the policy being replaced?",
                                kind="single_choice",
                                display_condition={"==": [{"var": "answers.IS_REPLACEMENT"}, "yes"]},
                                options=[_opt("no", "No"), _opt("yes", "Yes", 3, "auto_fail")])
    result.created = True


def _seed_transactions(db: Session, result: SeedResult) -> None:
    """Pending applications at different stages for the Status of Business (fictional clients)."""
    summit = result.tenants["annx-summit"]
    if db.scalar(select(Transaction.id).where(Transaction.tenant_id == summit.id).limit(1)):
        return
    alex = load_principal(db, principal_for(result.users["annx_dev_rep"]))
    jordan = load_principal(db, principal_for(result.users["annx_dev_rep2"]))

    tx, _ = transactions.create(db, alex, state="CA", carrier_code="EAC01", product_code="EAC-FIA-7")
    for section, value in [
        ("plan", {"plan_type": "traditional_ira", "owner_type": "individual"}),
        ("features", {"riders": ["Enhanced death benefit (fictional)"]}),
        ("parties", {"owner": {"first_name": "Maria", "last_name": "Delgado", "dob": "1958-04-12",
                               "tax_id_last4": "0417", "state": "CA", "email": "maria.delgado@example.com"},
                     "beneficiaries": [{"name": "Luis Delgado", "relationship": "spouse", "kind": "primary",
                                        "percent": 100}]}),
        ("payments", {"premium": 150000, "method": "direct_transfer", "is_replacement": False}),
        ("allocations", {"allocations": [{"code": "FIXED", "percent": 40}, {"code": "IDX-PTP", "percent": 60}],
                         "programs": []}),
    ]:
        transactions.save_section(db, alex, tx.id, section, value)

    tx, _ = transactions.create(db, alex, state="TX", carrier_code="EAC01", product_code="EAC-MYGA-5")
    transactions.save_section(db, alex, tx.id, "plan", {"plan_type": "non_qualified", "owner_type": "joint"})
    transactions.save_section(db, alex, tx.id, "parties", {"owner": {"first_name": "Henry", "last_name": "Osei",
                                                                     "dob": "1949-09-30"}})

    tx, _ = transactions.create(db, alex, state="FL", carrier_code="EAC01", product_code="EAC-FIA-10")
    transactions.delete(db, alex, tx.id)

    tx, _ = transactions.create(db, jordan, state="CO", carrier_code="EAC01", product_code="EAC-FIA-10")
    transactions.save_section(db, jordan, tx.id, "parties", {"owner": {"first_name": "Grace", "last_name": "Whitfield",
                                                                       "dob": "1961-01-22"}})
    transactions.save_section(db, jordan, tx.id, "payments", {"premium": 80000, "method": "check"})
    result.created = True


def _seed_validation(db: Session, result: SeedResult) -> None:
    """Maria Delgado's application is completed, its paperwork attached, and validated (passes, documents generated);
    Henry Osei's is validated while still incomplete (fails, with field-level errors)."""
    summit = result.tenants["annx-summit"]
    if db.scalar(select(ValidationRun.id).where(ValidationRun.tenant_id == summit.id).limit(1)):
        return
    alex = load_principal(db, principal_for(result.users["annx_dev_rep"]))
    by_owner = {t.owner_name: t for t in db.scalars(select(Transaction).where(Transaction.tenant_id == summit.id))}
    maria, henry = by_owner.get("Maria Delgado"), by_owner.get("Henry Osei")
    if maria is None or henry is None:
        return
    today = utcnow().date().isoformat()
    for section, value in [
        ("payments", {"premium": 150000, "method": "direct_transfer", "is_replacement": False,
                      "exchanges": [{"company": "Northwind Life (fictional)", "policy_number": "NW-55120",
                                     "amount": 150000}]}),
        ("payout", {"payout_option": "none_deferred"}),
        ("authorizations", {"e_signature": True, "disclosure_acknowledged": True, "signed_date": today}),
        ("questions", {"answers": {"RISK_TOLERANCE": "moderate", "TIME_HORIZON": "over_7",
                                   "LIQUID_SHARE": "25_to_50", "IS_REPLACEMENT": "no"}}),
    ]:
        transactions.save_section(db, alex, maria.id, section, value)
    for code, name in (("CLIENT_ID", "client-id.pdf"), ("TRANSFER_PAPERWORK", "transfer-request.pdf")):
        validation.add_attachment(db, alex, maria.id, name, "application/pdf",
                                  pdf.build(f"Synthetic {name}", [("p", "Synthetic attachment for the prototype.")]),
                                  code)
    validation.validate(db, alex, maria.id)
    validation.validate(db, alex, henry.id)
    result.created = True


def _seed_review(db: Session, result: SeedResult) -> None:
    """A replacement case for Evelyn Park with a surrender charge (AutoFail) is completed, validated and submitted, so
    it waits in Morgan Chen's review queue. Maria Delgado's validated case stays ready to submit."""
    summit = result.tenants["annx-summit"]
    if db.scalar(select(Transaction.id).where(Transaction.tenant_id == summit.id,
                                              Transaction.confirmation_number.is_not(None)).limit(1)):
        return
    alex = load_principal(db, principal_for(result.users["annx_dev_rep"]))
    tx, _ = transactions.create(db, alex, state="CA", carrier_code="EAC01", product_code="EAC-MYGA-5")
    today = utcnow().date().isoformat()
    for section, value in [
        ("plan", {"plan_type": "non_qualified", "owner_type": "individual"}),
        ("parties", {"owner": {"first_name": "Evelyn", "last_name": "Park", "dob": "1952-11-03",
                               "tax_id_last4": "7781", "state": "CA"},
                     "beneficiaries": [{"name": "Daniel Park", "relationship": "child", "percent": 100}]}),
        ("payments", {"premium": 220000, "method": "exchange_1035", "is_replacement": True,
                      "exchanges": [{"company": "Bayside Annuity (fictional)", "policy_number": "BA-3301",
                                     "amount": 220000}]}),
        ("allocations", {"allocations": [{"code": "FIXED-5", "percent": 100}], "programs": []}),
        ("payout", {"payout_option": "none_deferred"}),
        ("authorizations", {"e_signature": False, "disclosure_acknowledged": True, "replacement_notice_signed": True,
                            "signed_date": today}),
        ("questions", {"answers": {"RISK_TOLERANCE": "conservative", "TIME_HORIZON": "3_to_7",
                                   "LIQUID_SHARE": "over_50", "IS_REPLACEMENT": "yes", "SURRENDER_CHARGE": "yes"}}),
    ]:
        transactions.save_section(db, alex, tx.id, section, value)
    for code in ("CLIENT_ID", "REPLACEMENT_FORM", "TRANSFER_PAPERWORK"):
        validation.add_attachment(db, alex, tx.id, f"{code.lower()}.pdf", "application/pdf",
                                  pdf.build(f"Synthetic {code}", [("p", "Synthetic attachment for the prototype.")]),
                                  code)
    validation.validate(db, alex, tx.id)
    review.submit(db, alex, tx.id)
    result.created = True


def _seed_partners(db: Session) -> SeedResult:
    result = SeedResult()
    for spec in PARTNERS:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == spec.slug))
        if tenant is None:
            tenant = identity.create_tenant(db, spec.slug, spec.name)
            db.add(PartnerProfile(tenant_id=tenant.id, partner_type=spec.partner_type.value,
                                  partner_code=spec.partner_code))
            db.flush()
            audit.record(db, tenant_id=tenant.id, action="annx.partner.seeded", entity_type="partner",
                         entity_id=tenant.id, payload={"partner_type": spec.partner_type.value,
                                                       "partner_code": spec.partner_code}, actor_kind="system")
            result.created = True
        result.tenants[spec.slug] = tenant
        units = _seed_units(db, tenant.id, spec, result)
        roles = _seed_roles(db, tenant.id, spec, result)
        for u in spec.users:
            user = db.scalar(select(User).where(User.tenant_id == tenant.id, User.email == u.email))
            if user is None:
                user = identity.create_user(db, tenant.id, u.email, u.name, u.lifeannx_role)
                identity.issue_api_key(db, user, token=u.key, label="annx-dev")
                result.created = True
            result.users[u.key] = user
            access.grant(db, tenant.id, user.id, Business.ANNUITY, audit_it=False)  # Annx demo users: annuity only
            _seed_user_org(db, tenant.id, user, u, units, roles, result)
    return result


def _seed_units(db: Session, tenant_id: str, spec: SeedPartner, result: SeedResult) -> dict[str, BusinessUnit]:
    existing = {u.code: u for u in db.scalars(select(BusinessUnit).where(BusinessUnit.tenant_id == tenant_id))}
    for code, name, parent in spec.units:
        if code in existing:
            continue
        unit = BusinessUnit(tenant_id=tenant_id, code=code, name=name,
                            parent_id=existing[parent].id if parent else None)
        db.add(unit)
        db.flush()
        existing[code] = unit
        result.created = True
    for code, unit in existing.items():
        result.units[f"{spec.partner_code}:{code}"] = unit
    return existing


def _seed_roles(db: Session, tenant_id: str, spec: SeedPartner, result: SeedResult) -> dict[str, Role]:
    existing = {r.name: r for r in db.scalars(select(Role).where(Role.tenant_id == tenant_id))}
    system = _system(tenant_id, spec.partner_type.value, spec.partner_code)
    for t in ROLE_TEMPLATES:
        if t.partner_type == spec.partner_type.value and t.name not in existing:
            existing[t.name] = org.create_role(db, system, t.name, t.description, list(t.actions), audit_it=False)
            audit.record(db, tenant_id=tenant_id, action="annx.role.seeded", entity_type="role",
                         entity_id=existing[t.name].id, payload={"name": t.name, "actions": list(t.actions)},
                         actor_kind="system")
            result.created = True
    return existing


def _seed_user_org(db: Session, tenant_id: str, user: User, u: SeedUser, units: dict[str, BusinessUnit],
                   roles: dict[str, Role], result: SeedResult) -> None:
    if db.scalar(select(UserProfile).where(UserProfile.tenant_id == tenant_id, UserProfile.user_id == user.id)):
        return
    home = u.home or u.unit
    org.set_profile(db, tenant_id, user.id, u.persona, units[home].id if home else None)
    for role_name in u.roles:
        db.add(UserRole(tenant_id=tenant_id, user_id=user.id, role_id=roles[role_name].id,
                        business_unit_id=units[u.unit].id if u.unit else None))
    db.flush()
    result.created = True
