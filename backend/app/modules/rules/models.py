from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class RuleSetStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    RETIRED = "retired"


class RuleSet(TenantScoped, Base):
    """A versioned, immutable-once-activated set of rules. Rules are data, not code."""

    __tablename__ = "rule_sets"
    __table_args__ = (UniqueConstraint("tenant_id", "name", "version"),)

    name: Mapped[str] = mapped_column(String(100))
    version: Mapped[int] = mapped_column()
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default=RuleSetStatus.DRAFT.value)
    created_by: Mapped[str] = mapped_column(String(36))
    activated_by: Mapped[str | None] = mapped_column(String(36), default=None)
    activated_at: Mapped[datetime | None] = mapped_column(default=None)
    retired_at: Mapped[datetime | None] = mapped_column(default=None)


class Rule(TenantScoped, Base):
    __tablename__ = "rules"
    __table_args__ = (UniqueConstraint("rule_set_id", "code"),)

    rule_set_id: Mapped[str] = mapped_column(ForeignKey("rule_sets.id"), index=True)
    code: Mapped[str] = mapped_column(String(32))
    severity: Mapped[str] = mapped_column(String(16))
    field: Mapped[str] = mapped_column(String(120))
    applies_to: Mapped[list] = mapped_column(default=list)
    when: Mapped[dict | None] = mapped_column(default=None)
    logic: Mapped[dict] = mapped_column()
    message: Mapped[str] = mapped_column(String(300))
    fix: Mapped[str] = mapped_column(String(500))
    owner: Mapped[str] = mapped_column(String(32))


class RuleRun(TenantScoped, Base):
    """One readiness check. Findings are stored as produced, with rule codes and versions."""

    __tablename__ = "rule_runs"

    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    data_version: Mapped[int] = mapped_column()
    engine_version: Mapped[str] = mapped_column(String(16))
    input_hash: Mapped[str] = mapped_column(String(64))
    rule_sets: Mapped[list] = mapped_column(default=list)  # [{id, name, version}]
    score: Mapped[int] = mapped_column()
    blockers: Mapped[int] = mapped_column()
    warnings: Mapped[int] = mapped_column()
    findings: Mapped[list] = mapped_column(default=list)
    passed: Mapped[list] = mapped_column(default=list)
    not_applicable: Mapped[list] = mapped_column(default=list)
    trigger: Mapped[str] = mapped_column(String(16), default="user")  # user | submit | import
    created_by: Mapped[str | None] = mapped_column(String(36), default=None)
