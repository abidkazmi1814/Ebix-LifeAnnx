from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped, utcnow


class ReviewStatus(StrEnum):
    DRAFT = "draft"
    SUBMITTED = "submitted"  # waiting for a reviewer
    APPROVED = "approved"
    RETURNED = "returned"  # back to the advisor for changes
    CLOSED = "closed"  # ended without approval (e.g. client withdrew)


EDITABLE = {ReviewStatus.DRAFT, ReviewStatus.RETURNED}
OPEN = {ReviewStatus.DRAFT, ReviewStatus.SUBMITTED, ReviewStatus.RETURNED}


class BestInterestReview(TenantScoped, Base):
    """Documentation of an annuity best-interest recommendation and the reviewer's decision.

    The reviewer, not LifeAnnx and not AI, decides. LifeAnnx only checks the documentation is complete.
    """

    __tablename__ = "bi_reviews"

    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), default=ReviewStatus.DRAFT.value)
    consumer_profile: Mapped[dict] = mapped_column(default=dict)
    recommendation: Mapped[dict] = mapped_column(default=dict)
    rationale: Mapped[str] = mapped_column(Text, default="")
    alternatives: Mapped[list] = mapped_column(default=list)
    disclosures: Mapped[dict] = mapped_column(default=dict)
    replacement: Mapped[dict] = mapped_column(default=dict)
    data_version: Mapped[int] = mapped_column(default=1)
    check_results: Mapped[dict] = mapped_column(default=dict)
    created_by: Mapped[str | None] = mapped_column(String(36), default=None)
    submitted_by: Mapped[str | None] = mapped_column(String(36), default=None)
    submitted_at: Mapped[datetime | None] = mapped_column(default=None)
    decided_by: Mapped[str | None] = mapped_column(String(36), default=None)
    decided_at: Mapped[datetime | None] = mapped_column(default=None)
    decision_reason: Mapped[str | None] = mapped_column(Text, default=None)
    override_reason: Mapped[str | None] = mapped_column(Text, default=None)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
