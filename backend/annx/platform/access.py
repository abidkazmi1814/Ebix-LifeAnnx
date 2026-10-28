"""Business access for the unified Ebix LifeAnnx platform (plan U1, decision D-3).

Two businesses share one login: **life** (LifeAnnx — the existing life-insurance case modules) and **annuity** (Annx).
A user may open a business only with a grant in `annx_business_access`; the check runs on the server for every API
of that business, so hiding a menu is never the only protection. Each business keeps its own permissions inside it
(LifeAnnx role per user; Annx roles from actions per business unit), and their rules are not mixed.
"""

from enum import StrEnum

from fastapi import Depends
from sqlalchemy import ForeignKey, String, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.core.db import Base, TenantScoped
from app.core.deps import get_db
from app.core.errors import PermissionDenied
from app.modules.audit import service as audit
from app.modules.identity.deps import get_principal
from app.modules.identity.permissions import Principal


class Business(StrEnum):
    LIFE = "life"  # LifeAnnx
    ANNUITY = "annuity"  # Annx


LABELS = {Business.LIFE: "Life Insurance — LifeAnnx", Business.ANNUITY: "Annuity — Annx"}


class BusinessAccess(TenantScoped, Base):
    __tablename__ = "annx_business_access"
    __table_args__ = (UniqueConstraint("user_id", "business"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    business: Mapped[str] = mapped_column(String(16))
    granted_by: Mapped[str | None] = mapped_column(String(36), default=None)


def businesses_of(db: Session, user_id: str) -> list[str]:
    rows = db.scalars(select(BusinessAccess.business).where(BusinessAccess.user_id == user_id))
    return sorted(set(rows), key=[b.value for b in Business].index)


def grant(db: Session, tenant_id: str, user_id: str, business: str, granted_by: str | None = None,
          audit_it: bool = True) -> bool:
    if business not in Business.__members__.values():
        raise ValueError(f"unknown business {business!r}")
    if db.scalar(select(BusinessAccess.id).where(BusinessAccess.user_id == user_id,
                                                 BusinessAccess.business == business)):
        return False
    db.add(BusinessAccess(tenant_id=tenant_id, user_id=user_id, business=business, granted_by=granted_by))
    db.flush()
    if audit_it:
        audit.record(db, tenant_id=tenant_id, action="platform.business_access.granted", entity_type="user",
                     entity_id=user_id, payload={"business": business}, actor_id=granted_by,
                     actor_kind="user" if granted_by else "system")
    return True


def revoke(db: Session, tenant_id: str, user_id: str, business: str, revoked_by: str | None = None) -> bool:
    row = db.scalar(select(BusinessAccess).where(BusinessAccess.user_id == user_id,
                                                 BusinessAccess.business == business))
    if row is None:
        return False
    db.delete(row)
    db.flush()
    audit.record(db, tenant_id=tenant_id, action="platform.business_access.revoked", entity_type="user",
                 entity_id=user_id, payload={"business": business}, actor_id=revoked_by,
                 actor_kind="user" if revoked_by else "system")
    return True


def require_business(business: Business):  # noqa: ANN201
    """Router dependency: the signed-in user must hold access to this business."""

    def _dep(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> Principal:
        if business.value not in businesses_of(db, principal.user_id):
            raise PermissionDenied(f"you do not have access to {LABELS[business]}")
        return principal

    return _dep
