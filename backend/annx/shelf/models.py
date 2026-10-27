"""Distributor shelf and restriction tables (SPEC FR-12, FR-13, §8). Created by Annx migration 0004.

Both are append-only: a change adds a row, so the rows themselves are the history (BR-SHF-02, BR-RST-03, BR-RST-05).
"""

from datetime import date
from enum import StrEnum

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class ShelfState(StrEnum):
    ON = "on"
    OFF = "off"
    INHERIT = "inherit"  # a business unit follows the unit above it again (never firm-wide)


class ActivationMode(StrEnum):
    MANUAL = "manual"
    AUTOMATIC = "automatic"  # prototype default PD-17


class ProductActivation(TenantScoped, Base):
    """One shelf change: a carrier product switched on or off for an environment, firm-wide (business unit null) or
    for one business unit and the units below it (prototype default PD-16). The latest row per key is current."""

    __tablename__ = "annx_product_activation"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    position: Mapped[int] = mapped_column(default=0)  # order of changes within the firm (timestamps can tie)
    environment: Mapped[str] = mapped_column(String(16))
    carrier_code: Mapped[str] = mapped_column(String(32))
    carrier_product_code: Mapped[str] = mapped_column(String(40))
    business_unit_id: Mapped[str | None] = mapped_column(ForeignKey("annx_business_unit.id"), default=None)
    state: Mapped[str] = mapped_column(String(8))
    mode: Mapped[str] = mapped_column(String(10), default=ActivationMode.MANUAL)
    approved_by: Mapped[str | None] = mapped_column(String(36), default=None)  # None = automatic (system)
    note: Mapped[str] = mapped_column(String(300), default="")


class ShelfSetting(TenantScoped, Base):
    """Per environment: switch newly available carrier products on automatically (PD-17). Latest row is current."""

    __tablename__ = "annx_shelf_setting"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    position: Mapped[int] = mapped_column(default=0)
    environment: Mapped[str] = mapped_column(String(16))
    auto_activate: Mapped[bool] = mapped_column(default=False)
    changed_by: Mapped[str | None] = mapped_column(String(36), default=None)


class RestrictionLevel(StrEnum):  # BR-RST-01
    AVAILABILITY = "availability"
    CROSS_PRODUCT = "cross_product"
    CARRIER = "carrier"
    PRODUCT = "product"


class Restriction(TenantScoped, Base):
    """One version of a firm restriction (BR-RST-03). Versions of the same restriction share `series_id`; level,
    type and target are fixed per series, values and effective date change by adding a version."""

    __tablename__ = "annx_restriction"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    series_id: Mapped[str] = mapped_column(String(36), index=True)
    version: Mapped[int] = mapped_column(default=1)
    name: Mapped[str] = mapped_column(String(200))
    level: Mapped[str] = mapped_column(String(16))
    restriction_type: Mapped[str] = mapped_column(String(24))
    target_carrier_code: Mapped[str | None] = mapped_column(String(32), default=None)
    target_product_code: Mapped[str | None] = mapped_column(String(40), default=None)
    values: Mapped[dict] = mapped_column(default=dict)
    effective_date: Mapped[date] = mapped_column(Date)
    ended: Mapped[bool] = mapped_column(default=False)  # this version ends the restriction from its date
    note: Mapped[str] = mapped_column(String(300), default="")
    created_by: Mapped[str | None] = mapped_column(String(36), default=None)
