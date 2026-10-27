"""Fictional seed data. All names, carriers and people are invented.

Dev API keys are fixed so the frontend, e2e tests and README can use them. They are only
for local development and must never be seeded in a shared environment.

Usage: python -m app.seed
"""

from dataclasses import dataclass, field
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import utcnow
from app.modules.cases import service as cases
from app.modules.cases.models import Case, RequirementStatus
from app.modules.cases.schemas import CaseCreate
from app.modules.identity import service as identity
from app.modules.identity.models import Tenant, User
from app.modules.identity.permissions import Role
from app.modules.review import service as review
from app.modules.review.schemas import ReviewUpdate
from app.modules.rules import service as rules
from app.modules.rules.schemas import RuleSetCreate
from app.seed_data import AN_2088_REVIEW, NIGO_RULE_SET, SAMPLE_CASES


@dataclass
class SeedUser:
    key: str
    email: str
    name: str
    role: Role


@dataclass
class SeedTenant:
    slug: str
    name: str
    users: list[SeedUser] = field(default_factory=list)


TENANTS = [
    SeedTenant(
        "summit",
        "Summit Ridge Brokerage (fictional IMO)",
        [
            SeedUser("lax_dev_summit_advisor", "alex.rivera@summit.example", "Alex Rivera", Role.ADVISOR),
            SeedUser("lax_dev_summit_advisor2", "jordan.lee@summit.example", "Jordan Lee", Role.ADVISOR),
            SeedUser("lax_dev_summit_cm", "priya.shah@summit.example", "Priya Shah", Role.CASE_MANAGER),
            SeedUser("lax_dev_summit_reviewer", "morgan.chen@summit.example", "Morgan Chen", Role.REVIEWER),
            SeedUser("lax_dev_summit_admin", "sam.okafor@summit.example", "Sam Okafor", Role.ADMIN),
            SeedUser("lax_dev_summit_admin2", "taylor.brooks@summit.example", "Taylor Brooks", Role.ADMIN),
        ],
    ),
    SeedTenant(
        "harbor",
        "Harborview Financial (fictional BGA)",
        [
            SeedUser("lax_dev_harbor_advisor", "casey.nguyen@harbor.example", "Casey Nguyen", Role.ADVISOR),
            SeedUser("lax_dev_harbor_cm", "riley.adams@harbor.example", "Riley Adams", Role.CASE_MANAGER),
            SeedUser("lax_dev_harbor_reviewer", "drew.patel@harbor.example", "Drew Patel", Role.REVIEWER),
            SeedUser("lax_dev_harbor_admin", "jamie.ortiz@harbor.example", "Jamie Ortiz", Role.ADMIN),
            SeedUser("lax_dev_harbor_admin2", "avery.kim@harbor.example", "Avery Kim", Role.ADMIN),
        ],
    ),
]


@dataclass
class SeedResult:
    tenants: dict[str, Tenant] = field(default_factory=dict)
    users: dict[str, User] = field(default_factory=dict)  # keyed by dev API key
    cases: dict[str, Case] = field(default_factory=dict)  # keyed by case number
    created: bool = False


def seed_identity(db: Session) -> SeedResult:
    result = SeedResult()
    for spec in TENANTS:
        tenant = db.scalar(select(Tenant).where(Tenant.slug == spec.slug))
        if tenant is None:
            tenant = identity.create_tenant(db, spec.slug, spec.name)
            result.created = True
        result.tenants[spec.slug] = tenant
        for u in spec.users:
            user = db.scalar(select(User).where(User.tenant_id == tenant.id, User.email == u.email))
            if user is None:
                user = identity.create_user(db, tenant.id, u.email, u.name, u.role)
                identity.issue_api_key(db, user, token=u.key)
            result.users[u.key] = user
    return result


def seed_cases(db: Session, result: SeedResult) -> None:
    now = utcnow()
    for spec in SAMPLE_CASES:
        tenant = result.tenants[spec["tenant"]]
        existing = cases.find_by_number(db, tenant.id, spec["case_number"])
        if existing:
            result.cases[spec["case_number"]] = existing
            continue
        case = cases.create_case(
            db,
            tenant.id,
            CaseCreate(
                case_number=spec["case_number"],
                partner_ref=spec["partner_ref"],
                product_type=spec["product_type"],
                product_name=spec["product_name"],
                carrier_name=spec["carrier_name"],
                app_data=spec["app_data"],
            ),
            advisor_user_id=result.users[spec["advisor_key"]].id,
            actor_id=None,
            source="system",
        )
        for r in spec["requirements"]:
            req = cases.open_requirement(
                db, case, code=r["code"], description=r["description"], sla_days=r["sla_days"], source="system",
                opened_at=now - timedelta(days=r["opened_days_ago"]),
            )
            if "received_days_ago" in r:
                cases.set_requirement_status(db, case, req, RequirementStatus.RECEIVED, source="system",
                                             at=now - timedelta(days=r["received_days_ago"]))
        result.cases[spec["case_number"]] = case


def seed_rules(db: Session, result: SeedResult) -> None:
    """Admin creates the rule set; a second admin activates it (four-eyes)."""
    for slug in ("summit", "harbor"):
        tenant = result.tenants[slug]
        if rules.active_rule_sets(db, tenant.id):
            continue
        creator = identity.principal_for(result.users[f"lax_dev_{slug}_admin"])
        approver = identity.principal_for(result.users[f"lax_dev_{slug}_admin2"])
        rule_set = rules.create_rule_set(db, creator, RuleSetCreate.model_validate(NIGO_RULE_SET))
        rules.activate_rule_set(db, approver, rule_set.id)


def seed_reviews(db: Session, result: SeedResult) -> None:
    case = result.cases["AN-2088"]
    if review.latest_review_for_case(db, case):
        return
    advisor = identity.principal_for(result.users["lax_dev_summit_advisor2"])
    bi = review.create_review(db, advisor, case)
    review.update_review(db, advisor, case, bi, ReviewUpdate.model_validate(AN_2088_REVIEW))
    review.submit_review(db, advisor, case, bi)


def seed_all(db: Session) -> SeedResult:
    result = seed_identity(db)
    seed_cases(db, result)
    seed_rules(db, result)
    seed_reviews(db, result)
    return result


def main() -> None:
    from app.core.config import get_settings
    from app.core.db import Database

    database = Database(get_settings().database_url)
    database.create_all()
    with database.sessionmaker() as db:
        seed_all(db)
        db.commit()
    print("Seeded. Dev API keys:")
    for t in TENANTS:
        for u in t.users:
            print(f"  {t.slug:<8} {u.role.value:<13} {u.name:<15} {u.key}")
    print("Sample cases: " + ", ".join(c["case_number"] for c in SAMPLE_CASES))


if __name__ == "__main__":
    main()
