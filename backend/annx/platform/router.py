from datetime import date, datetime

from fastapi import APIRouter, Depends, Header, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from annx.identity import load_principal
from annx.organization.models import PartnerProfile
from annx.platform import dashboards, life
from annx.platform.access import LABELS, Business, businesses_of, require_business
from app.core.deps import get_db
from app.modules.cases import service as cases
from app.modules.identity.deps import get_principal, require
from app.modules.identity.models import Tenant, User
from app.modules.identity.permissions import Perm, Principal

router = APIRouter(tags=["platform"])


class BusinessOut(BaseModel):
    id: str
    label: str


class PlatformMe(BaseModel):
    user_id: str
    name: str
    email: str
    tenant_name: str
    lifeannx_role: str  # the user's role inside LifeAnnx (used only by the life business)
    annx_partner_code: str | None  # set when the firm is an Annx partner
    businesses: list[BusinessOut]


@router.get("/platform/me", response_model=PlatformMe)
def platform_me(p: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> PlatformMe:
    """Who is signed in and which businesses they may open — works for every user of the platform."""
    user = db.get(User, p.user_id)
    tenant = db.get(Tenant, p.tenant_id)
    partner = db.scalar(select(PartnerProfile.partner_code).where(PartnerProfile.tenant_id == p.tenant_id))
    return PlatformMe(user_id=p.user_id, name=user.name, email=user.email, tenant_name=tenant.name,
                      lifeannx_role=user.role, annx_partner_code=partner,
                      businesses=[BusinessOut(id=b, label=LABELS[Business(b)]) for b in businesses_of(db, p.user_id)])


@router.get("/platform/life-dashboard", dependencies=[Depends(require_business(Business.LIFE))])
def life_dashboard(p: Principal = Depends(require(Perm.CASE_READ)), db: Session = Depends(get_db)) -> dict:
    """Life Insurance dashboard: life cases only; LifeAnnx annuity cases listed apart as legacy (D-1)."""
    return dashboards.life_dashboard(db, p)


@router.get("/platform/overview")
def overview(p: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> dict:
    """Executive Overview and the selection-page cards: headline counts for each business the user has (D-4).

    A business the user has no access to is left out (null); each count follows that business's own visibility.
    """
    mine = businesses_of(db, p.user_id)
    return {
        "life": dashboards.life_overview(db, p) if Business.LIFE in mine else None,
        "annuity": dashboards.annuity_overview(db, load_principal(db, p)) if Business.ANNUITY in mine else None,
    }


# ------------------------------------------------------------ life products and new life cases (Phase 3)

life_access = [Depends(require_business(Business.LIFE))]


class LifeProductIn(life.ProductFields):
    code: str = Field(min_length=2, max_length=40)


class LifeProductOut(BaseModel):
    id: str
    code: str
    version: int
    name: str
    carrier_name: str
    product_type: str
    illustration_version: str | None
    status: str
    retired_at: date | None
    created_at: datetime


class LifeAdvisorOut(BaseModel):
    id: str
    name: str


class LifeCaseIn(BaseModel):
    product_code: str = Field(min_length=2, max_length=40)
    advisor_user_id: str | None = None  # required unless the creator is an advisor (LifeAnnx rule)


class LifeCaseCreated(BaseModel):
    case_id: str
    case_number: str
    product_code: str
    product_version: int
    created: bool


class SectionIn(BaseModel):
    value: dict
    expected_version: int | None = None


def _product_out(x: life.LifeProduct) -> LifeProductOut:
    return LifeProductOut.model_validate(x, from_attributes=True)


@router.get("/platform/life-products", response_model=list[LifeProductOut], dependencies=life_access)
def life_products(include_retired: bool = False, p: Principal = Depends(require(Perm.CASE_READ)),
                  db: Session = Depends(get_db)) -> list[LifeProductOut]:
    """The organization's life products. Retired versions only for those who manage the catalogue."""
    return [_product_out(x) for x in life.products(db, p.tenant_id, include_retired and p.has(Perm.RULESET_MANAGE))]


@router.post("/platform/life-products", response_model=LifeProductOut, status_code=201, dependencies=life_access)
def create_life_product(body: LifeProductIn, p: Principal = Depends(require(Perm.RULESET_MANAGE)),
                        db: Session = Depends(get_db)) -> LifeProductOut:
    product = life.create_product(db, p, body.code, body)
    db.commit()
    return _product_out(product)


@router.put("/platform/life-products/{code}", response_model=LifeProductOut, dependencies=life_access)
def revise_life_product(code: str, body: life.ProductFields, p: Principal = Depends(require(Perm.RULESET_MANAGE)),
                        db: Session = Depends(get_db)) -> LifeProductOut:
    product = life.revise_product(db, p, code, body)
    db.commit()
    return _product_out(product)


@router.post("/platform/life-products/{code}/retire", response_model=LifeProductOut, dependencies=life_access)
def retire_life_product(code: str, p: Principal = Depends(require(Perm.RULESET_MANAGE)),
                        db: Session = Depends(get_db)) -> LifeProductOut:
    product = life.retire_product(db, p, code)
    db.commit()
    return _product_out(product)


@router.get("/platform/life-advisors", response_model=list[LifeAdvisorOut], dependencies=life_access)
def life_advisors(p: Principal = Depends(require(Perm.CASE_EDIT)), db: Session = Depends(get_db)) -> list:
    """Advisors a case manager can assign a new case to (LifeAnnx's user list needs user:read, which they lack)."""
    return [LifeAdvisorOut(id=u.id, name=u.name) for u in life.advisors(db, p.tenant_id)]


@router.post("/platform/life-cases", response_model=LifeCaseCreated, dependencies=life_access)
def create_life_case(body: LifeCaseIn, response: Response,
                     idempotency_key: str | None = Header(None, max_length=80),
                     p: Principal = Depends(require(Perm.CASE_EDIT)), db: Session = Depends(get_db)) -> LifeCaseCreated:
    case, origin, created = life.create_case(db, p, body.product_code, body.advisor_user_id, idempotency_key)
    db.commit()
    response.status_code = 201 if created else 200
    return LifeCaseCreated(case_id=case.id, case_number=case.case_number, product_code=origin.product_code,
                           product_version=origin.product_version, created=created)


@router.put("/platform/life-cases/{case_id}/sections/{section}", dependencies=life_access)
def save_life_section(case_id: str, section: str, body: SectionIn, p: Principal = Depends(require(Perm.CASE_EDIT)),
                      db: Session = Depends(get_db)) -> dict:
    """One application section, checked for formats, saved through LifeAnnx's own case update."""
    case = life.save_section(db, p, case_id, section, body.value, body.expected_version)
    db.commit()
    origin = life.origin_of(db, p.tenant_id, case.id)
    return {**cases.case_detail(db, case),
            "origin": {"product_code": origin.product_code, "product_version": origin.product_version}
            if origin else None}
