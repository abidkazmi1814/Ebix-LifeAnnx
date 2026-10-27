from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped, utcnow


class ProductType(StrEnum):
    TERM_LIFE = "term_life"
    WHOLE_LIFE = "whole_life"
    UL = "ul"
    IUL = "iul"
    VUL = "vul"
    FIA = "fia"
    RILA = "rila"
    MYGA = "myga"
    SPIA = "spia"
    VA = "va"


ANNUITY_PRODUCTS = {ProductType.FIA, ProductType.RILA, ProductType.MYGA, ProductType.SPIA, ProductType.VA}


def product_line(product_type: str) -> str:
    return "annuity" if ProductType(product_type) in ANNUITY_PRODUCTS else "life"


class CaseStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    IN_UNDERWRITING = "in_underwriting"
    NIGO = "nigo"
    APPROVED = "approved"
    ISSUED = "issued"
    DECLINED = "declined"  # carrier decision received via integration, never set by LifeAnnx logic or AI
    WITHDRAWN = "withdrawn"


EDITABLE_STATUSES = {CaseStatus.DRAFT, CaseStatus.NIGO}
SUBMITTABLE_STATUSES = {CaseStatus.DRAFT, CaseStatus.NIGO}


class Case(TenantScoped, Base):
    __tablename__ = "cases"
    __table_args__ = (
        UniqueConstraint("tenant_id", "case_number"),
        UniqueConstraint("tenant_id", "partner_ref"),
    )

    case_number: Mapped[str] = mapped_column(String(40))
    partner_ref: Mapped[str | None] = mapped_column(String(100), default=None)
    product_type: Mapped[str] = mapped_column(String(20))
    product_name: Mapped[str] = mapped_column(String(200), default="")
    carrier_name: Mapped[str] = mapped_column(String(200), default="")
    advisor_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[str] = mapped_column(String(24), default=CaseStatus.DRAFT.value)
    carrier_status: Mapped[str | None] = mapped_column(String(100), default=None)
    # Application facts as captured by the e-app / advisor. The carrier remains system of record.
    app_data: Mapped[dict] = mapped_column(default=dict)
    data_version: Mapped[int] = mapped_column(default=1)
    submitted_at: Mapped[datetime | None] = mapped_column(default=None)
    submitted_by: Mapped[str | None] = mapped_column(String(36), default=None)
    submit_override_reason: Mapped[str | None] = mapped_column(Text, default=None)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class CaseEvent(TenantScoped, Base):
    """Case timeline entry. `source` says where it came from: user | rules | ai | import | system."""

    __tablename__ = "case_events"

    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    type: Mapped[str] = mapped_column(String(48))
    source: Mapped[str] = mapped_column(String(16))
    summary: Mapped[str] = mapped_column(String(500))
    detail: Mapped[dict] = mapped_column(default=dict)
    actor_id: Mapped[str | None] = mapped_column(String(36), default=None)
    occurred_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)


class RequirementStatus(StrEnum):
    OPEN = "open"
    RECEIVED = "received"
    WAIVED = "waived"


class Requirement(TenantScoped, Base):
    __tablename__ = "requirements"

    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    code: Mapped[str] = mapped_column(String(48))
    description: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(16), default=RequirementStatus.OPEN.value)
    source: Mapped[str] = mapped_column(String(16), default="user")
    opened_at: Mapped[datetime] = mapped_column(default=utcnow)
    sla_days: Mapped[int] = mapped_column(default=10)
    due_at: Mapped[datetime] = mapped_column()
    received_at: Mapped[datetime | None] = mapped_column(default=None)


class TaskStatus(StrEnum):
    OPEN = "open"
    DONE = "done"
    CANCELLED = "cancelled"


class Task(TenantScoped, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        # At most one OPEN task per finding key per case: re-running a check never duplicates work.
        Index(
            "uq_tasks_open_dedupe",
            "tenant_id",
            "case_id",
            "dedupe_key",
            unique=True,
            sqlite_where=text("status = 'open'"),
            postgresql_where=text("status = 'open'"),
        ),
    )

    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    detail: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(16), default="user")  # user | finding
    rule_code: Mapped[str | None] = mapped_column(String(48), default=None)
    rule_version: Mapped[int | None] = mapped_column(default=None)
    field: Mapped[str | None] = mapped_column(String(120), default=None)
    severity: Mapped[str | None] = mapped_column(String(16), default=None)
    owner_role: Mapped[str] = mapped_column(String(32), default="case_manager")
    assignee_user_id: Mapped[str | None] = mapped_column(String(36), default=None)
    dedupe_key: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(16), default=TaskStatus.OPEN.value)
    completed_at: Mapped[datetime | None] = mapped_column(default=None)
    created_by: Mapped[str | None] = mapped_column(String(36), default=None)
