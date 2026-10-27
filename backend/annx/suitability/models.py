"""Distributor suitability questions, question groups and review stops (SPEC FR-16, US-17, §8). Migration 0005.

Rows keep a stable id (transactions store answers against question codes) and a version number; every change also
writes a full snapshot to `annx_config_history`, so the history is complete (LA-QST-08). Nothing is deleted: a
question, group or stop is retired.
"""

from enum import StrEnum

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class AnswerFlag(StrEnum):  # SPEC FR-16
    NONE = "none"
    AUTO_FAIL = "auto_fail"  # forces review (BR-SUI-02)
    WARNING = "warning"  # reviewer attention, never blocks (BR-SUI-04)


class QuestionKind(StrEnum):
    SINGLE_CHOICE = "single_choice"
    MULTI_CHOICE = "multi_choice"


class QuestionGroup(TenantScoped, Base):
    __tablename__ = "annx_question_group"
    __table_args__ = (UniqueConstraint("tenant_id", "code"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200))
    threshold: Mapped[int | None] = mapped_column(default=None)  # None = this group never routes by score
    position: Mapped[int] = mapped_column(default=0)
    active: Mapped[bool] = mapped_column(default=True)
    version: Mapped[int] = mapped_column(default=1)


class Question(TenantScoped, Base):
    __tablename__ = "annx_question"
    __table_args__ = (UniqueConstraint("tenant_id", "code"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    group_id: Mapped[str] = mapped_column(ForeignKey("annx_question_group.id"), index=True)
    code: Mapped[str] = mapped_column(String(40))
    text: Mapped[str] = mapped_column(Text)
    help_text: Mapped[str] = mapped_column(String(500), default="")
    kind: Mapped[str] = mapped_column(String(16), default=QuestionKind.SINGLE_CHOICE)
    # answer options: [{"code", "label", "score", "flag"}] (SPEC §8 ANSWER_OPTION, kept with the question)
    options: Mapped[list] = mapped_column(default=list)
    required: Mapped[bool] = mapped_column(default=True)
    display_condition: Mapped[dict | None] = mapped_column(default=None)  # JSON-logic; None = always shown
    required_condition: Mapped[dict | None] = mapped_column(default=None)  # JSON-logic; None = use `required`
    position: Mapped[int] = mapped_column(default=0)
    active: Mapped[bool] = mapped_column(default=True)
    version: Mapped[int] = mapped_column(default=1)


class ReviewStop(TenantScoped, Base):
    """Where routed cases wait for a reviewer. One active stop in the MVP (LA-REV-07)."""

    __tablename__ = "annx_review_stop"
    __table_args__ = (UniqueConstraint("tenant_id", "code"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    code: Mapped[str] = mapped_column(String(40))
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(String(500), default="")
    active: Mapped[bool] = mapped_column(default=True)
    version: Mapped[int] = mapped_column(default=1)


class ConfigHistory(TenantScoped, Base):
    """A snapshot of a suitability configuration item after each change (LA-QST-08)."""

    __tablename__ = "annx_config_history"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    position: Mapped[int] = mapped_column(default=0)
    entity_type: Mapped[str] = mapped_column(String(24))  # question | question_group | review_stop
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    version: Mapped[int] = mapped_column()
    action: Mapped[str] = mapped_column(String(16))  # created | changed | retired | reactivated
    snapshot: Mapped[dict] = mapped_column(default=dict)
    changed_by: Mapped[str | None] = mapped_column(String(36), default=None)
    note: Mapped[str] = mapped_column(String(300), default="")
