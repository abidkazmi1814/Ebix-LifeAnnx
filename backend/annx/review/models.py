"""Review decisions and the notification outbox (SPEC FR-07, FR-19, US-08, US-10, §8). Migration 0008.

Notifications are written to an outbox table and shown in the app; nothing is ever emailed (PD-11).
"""

from enum import StrEnum

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class Outcome(StrEnum):  # BR-REV-02
    APPROVE = "approve"
    DECLINE = "decline"
    CLOSE = "close"


class ReviewDecision(TenantScoped, Base):
    """A reviewer's decision (LA-REV-04…06): time, reviewer, outcome and comment (≤ 8,000 characters)."""

    __tablename__ = "annx_review_decision"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("annx_transaction.id"), index=True)
    review_stop_id: Mapped[str | None] = mapped_column(String(36), default=None)
    validation_run_id: Mapped[str | None] = mapped_column(String(36), default=None)
    outcome: Mapped[str] = mapped_column(String(10))
    comment: Mapped[str] = mapped_column(Text, default="")
    reviewer_id: Mapped[str] = mapped_column(String(36))


class Notification(TenantScoped, Base):
    """An email or alert in the outbox (LA-NTF-01…03). Never sent (PD-11)."""

    __tablename__ = "annx_notification"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    recipient_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    recipient_email: Mapped[str] = mapped_column(String(320))
    channel: Mapped[str] = mapped_column(String(8))  # email | alert
    kind: Mapped[str] = mapped_column(String(32))
    subject: Mapped[str] = mapped_column(String(300))
    body: Mapped[str] = mapped_column(Text, default="")
    transaction_id: Mapped[str | None] = mapped_column(String(36), default=None, index=True)
    read: Mapped[bool] = mapped_column(default=False)
