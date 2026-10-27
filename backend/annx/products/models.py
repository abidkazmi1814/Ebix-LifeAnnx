"""Carrier product onboarding tables (SPEC §3.4, §3.5, §8). Created by Annx migration 0003."""

from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import Date, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class Environment(StrEnum):
    TEST = "test"
    PREPROD = "preprod"
    PROD = "prod"


NEXT_ENVIRONMENT = {Environment.TEST: Environment.PREPROD, Environment.PREPROD: Environment.PROD}


class MessageStatus(StrEnum):  # SPEC US-11
    NEW = "new"
    IN_PROCESS = "in_process"
    ACCEPTED = "accepted"
    FAILED = "failed"


class ProfileStatus(StrEnum):  # SPEC §3.5 profile lifecycle
    NEW = "new"
    VALIDATION_IN_PROCESS = "validation_in_process"
    VALID = "valid"
    INVALID = "invalid"
    DEPLOYING = "deploying"
    READY = "ready"
    SCHEDULED = "scheduled"
    ACTIVE = "active"
    INACTIVE = "inactive"


class ProfileMessage(TenantScoped, Base):
    """An uploaded carrier file. The file content is kept here in place of object storage (prototype)."""

    __tablename__ = "annx_profile_message"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    environment: Mapped[str | None] = mapped_column(String(16), default=None)
    status: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    uploaded_by: Mapped[str] = mapped_column(String(36))
    errors: Mapped[list] = mapped_column(default=list)  # message-level errors (file could not be read)
    summary: Mapped[dict] = mapped_column(default=dict)


class DistributorProfile(TenantScoped, Base):
    __tablename__ = "annx_distributor_profile"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    message_id: Mapped[str | None] = mapped_column(ForeignKey("annx_profile_message.id"), default=None)
    environment: Mapped[str] = mapped_column(String(16))
    code: Mapped[str] = mapped_column(String(40))
    version: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(200))
    distributor_partner_code: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(24))
    validation_errors: Mapped[list] = mapped_column(default=list)
    activated_at: Mapped[datetime | None] = mapped_column(default=None)
    activated_by: Mapped[str | None] = mapped_column(String(36), default=None)
    promoted_from_id: Mapped[str | None] = mapped_column(String(36), default=None)


class ProductProfile(TenantScoped, Base):
    __tablename__ = "annx_product_profile"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    message_id: Mapped[str | None] = mapped_column(ForeignKey("annx_profile_message.id"), default=None)
    environment: Mapped[str] = mapped_column(String(16))
    carrier_product_code: Mapped[str] = mapped_column(String(40))
    version: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(200))
    product_type: Mapped[str] = mapped_column(String(16))
    definition: Mapped[dict] = mapped_column(default=dict)  # states, ages, premium, riders, allocations, rules
    status: Mapped[str] = mapped_column(String(24))
    validation_errors: Mapped[list] = mapped_column(default=list)
    scheduled_activation: Mapped[date | None] = mapped_column(Date, default=None)
    activated_at: Mapped[datetime | None] = mapped_column(default=None)
    activated_by: Mapped[str | None] = mapped_column(String(36), default=None)
    promoted_from_id: Mapped[str | None] = mapped_column(String(36), default=None)


class ProfileLink(TenantScoped, Base):
    """Binds a product profile to a distributor profile (SPEC §3.4 step 2.4)."""

    __tablename__ = "annx_profile_link"
    __table_args__ = (UniqueConstraint("product_profile_id", "distributor_profile_id"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    product_profile_id: Mapped[str] = mapped_column(ForeignKey("annx_product_profile.id"), index=True)
    distributor_profile_id: Mapped[str] = mapped_column(ForeignKey("annx_distributor_profile.id"), index=True)


class StatusHistory(TenantScoped, Base):
    """Every status change of a message or profile (SPEC FR-11 "status history"). Nothing is purged (G-31)."""

    __tablename__ = "annx_profile_status_history"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    subject_type: Mapped[str] = mapped_column(String(24))  # message | product_profile | distributor_profile
    subject_id: Mapped[str] = mapped_column(String(36), index=True)
    position: Mapped[int] = mapped_column(default=0)  # order within the subject (timestamps can tie)
    from_status: Mapped[str | None] = mapped_column(String(24), default=None)
    to_status: Mapped[str] = mapped_column(String(24))
    actor_id: Mapped[str | None] = mapped_column(String(36), default=None)
    note: Mapped[str] = mapped_column(String(300), default="")
