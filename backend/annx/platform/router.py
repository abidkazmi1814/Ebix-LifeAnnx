from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from annx.identity import load_principal
from annx.organization.models import PartnerProfile
from annx.platform import dashboards
from annx.platform.access import LABELS, Business, businesses_of, require_business
from app.core.deps import get_db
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
