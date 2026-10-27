"""Organization tables: partner profile, business-unit hierarchy, roles composed of actions, assignments.

Schema is created only by the Annx migrations (0001, 0002).
"""

from enum import StrEnum

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class PartnerType(StrEnum):
    CARRIER = "carrier"
    DISTRIBUTOR = "distributor"
    PLATFORM = "platform"  # LifeAnnx platform operator (SPEC §2)


class PartnerProfile(TenantScoped, Base):
    """Marks a LifeAnnx tenant as a carrier, distributor or the platform operator."""

    __tablename__ = "annx_partner_profile"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), unique=True, index=True)
    partner_type: Mapped[str] = mapped_column(String(16))
    partner_code: Mapped[str] = mapped_column(String(32), unique=True)  # SPEC FR-01 "partner code"


class BusinessUnit(TenantScoped, Base):
    """Node of a partner's business-unit hierarchy (unlimited levels, SPEC FR-02). One root per partner."""

    __tablename__ = "annx_business_unit"
    __table_args__ = (UniqueConstraint("tenant_id", "code"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("annx_business_unit.id"), default=None, index=True)
    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str] = mapped_column(String(32))


class Role(TenantScoped, Base):
    """A firm-defined role composed of actions (SPEC FR-02)."""

    __tablename__ = "annx_role"
    __table_args__ = (UniqueConstraint("tenant_id", "name"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(300), default="")


class RoleAction(TenantScoped, Base):
    __tablename__ = "annx_role_action"
    __table_args__ = (UniqueConstraint("role_id", "action"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    role_id: Mapped[str] = mapped_column(ForeignKey("annx_role.id"), index=True)
    action: Mapped[str] = mapped_column(String(64))


class UserRole(TenantScoped, Base):
    """A role held by a user in one business unit (and its descendants), or across all units when unit is null."""

    __tablename__ = "annx_user_role"
    __table_args__ = (UniqueConstraint("user_id", "role_id", "business_unit_id"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    role_id: Mapped[str] = mapped_column(ForeignKey("annx_role.id"), index=True)
    business_unit_id: Mapped[str | None] = mapped_column(ForeignKey("annx_business_unit.id"), default=None)


class UserProfile(TenantScoped, Base):
    """Annx-specific user facts: persona label and home business unit (where the user's transactions belong)."""

    __tablename__ = "annx_user_profile"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)
    persona: Mapped[str] = mapped_column(String(100), default="")
    home_unit_id: Mapped[str | None] = mapped_column(ForeignKey("annx_business_unit.id"), default=None)
