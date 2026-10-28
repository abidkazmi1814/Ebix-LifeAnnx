"""Development data for the unified Ebix LifeAnnx platform (plan U1, decisions D-2 and D-3). All of it is fictional.

- The LifeAnnx demo organizations, users (lax_dev_* keys) and cases are seeded with LifeAnnx's own seed, unchanged,
  and those users get the life business only.
- Annx demo users get the annuity business only (granted in `annx.seed`).
- The LifeAnnx life-insurance sample cases (not its annuity ones, D-1) are also seeded into Summit Ridge Securities,
  the administrator's firm, so one sign-in sees both businesses of one firm. Their advisors are the matching Summit
  Ridge Securities people, and the NIGO rule set is created and approved by two firm administrators (four-eyes).
"""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from annx.platform import access
from annx.platform.access import Business
from annx.platform.life import LifeProduct
from app import seed as lifeannx_seed
from app.core.db import utcnow
from app.modules.cases import service as cases
from app.modules.cases.models import ProductType, RequirementStatus
from app.modules.cases.schemas import CaseCreate
from app.modules.identity import service as identity
from app.modules.identity.models import User
from app.modules.rules import service as rules
from app.modules.rules.schemas import RuleSetCreate
from app.seed_data import NIGO_RULE_SET, SAMPLE_CASES

LIFE_PRODUCTS = {ProductType.TERM_LIFE, ProductType.WHOLE_LIFE, ProductType.UL, ProductType.IUL, ProductType.VUL}
# LifeAnnx sample advisor -> the same person at Summit Ridge Securities (Annx dev key)
SUMMIT_ADVISORS = {"lax_dev_summit_advisor": "annx_dev_rep", "lax_dev_summit_advisor2": "annx_dev_rep2"}
SUMMIT_RULES_CREATOR, SUMMIT_RULES_APPROVER = "annx_dev_firm_admin", "annx_dev_product_admin"
# Phase 3 life catalogue: the life products the LifeAnnx sample cases already name (nothing invented).
CATALOGUE_PRODUCTS = [
    ("TERM-20", "Level Term 20 (fictional)", "Example Mutual Life (fictional)", "term_life", None),
    ("TERM-30", "Term 30 (fictional)", "Example Mutual Life (fictional)", "term_life", None),
    ("IUL-SUMMIT", "Summit Index UL (fictional)", "Example Mutual Life (fictional)", "iul", "2026.2"),
]


def seed_platform(db: Session, annx_users: dict[str, User], summit_tenant_id: str) -> None:
    result = lifeannx_seed.seed_all(db)
    for user in result.users.values():
        access.grant(db, user.tenant_id, user.id, Business.LIFE, audit_it=False)
    _seed_summit_life_cases(db, annx_users, summit_tenant_id)
    for tenant_id in {*(t.id for t in result.tenants.values()), summit_tenant_id}:
        _seed_life_products(db, tenant_id)
    if not rules.active_rule_sets(db, summit_tenant_id):
        rule_set = rules.create_rule_set(db, identity.principal_for(annx_users[SUMMIT_RULES_CREATOR]),
                                         RuleSetCreate.model_validate(NIGO_RULE_SET))
        rules.activate_rule_set(db, identity.principal_for(annx_users[SUMMIT_RULES_APPROVER]), rule_set.id)


def _seed_life_products(db: Session, tenant_id: str) -> None:
    if db.scalar(select(LifeProduct.id).where(LifeProduct.tenant_id == tenant_id).limit(1)):
        return
    for code, name, carrier, product_type, illustration in CATALOGUE_PRODUCTS:
        db.add(LifeProduct(tenant_id=tenant_id, code=code, version=1, name=name, carrier_name=carrier,
                           product_type=product_type, illustration_version=illustration))
    db.flush()


def _seed_summit_life_cases(db: Session, annx_users: dict[str, User], tenant_id: str) -> None:
    now = utcnow()
    for spec in SAMPLE_CASES:
        if spec["tenant"] != "summit" or spec["product_type"] not in LIFE_PRODUCTS:
            continue
        if cases.find_by_number(db, tenant_id, spec["case_number"]):
            continue
        case = cases.create_case(
            db, tenant_id,
            CaseCreate(case_number=spec["case_number"], partner_ref=spec["partner_ref"],
                       product_type=spec["product_type"], product_name=spec["product_name"],
                       carrier_name=spec["carrier_name"], app_data=spec["app_data"]),
            advisor_user_id=annx_users[SUMMIT_ADVISORS[spec["advisor_key"]]].id, actor_id=None, source="system",
        )
        for r in spec["requirements"]:
            req = cases.open_requirement(db, case, code=r["code"], description=r["description"],
                                         sla_days=r["sla_days"], source="system",
                                         opened_at=now - timedelta(days=r["opened_days_ago"]))
            if "received_days_ago" in r:
                cases.set_requirement_status(db, case, req, RequirementStatus.RECEIVED, source="system",
                                             at=now - timedelta(days=r["received_days_ago"]))
