"""Transactions, their timeline and per-user screen settings (SPEC FR-03, FR-04, §3.5, §8). Migration 0006.

The wizard's sections are kept as one JSON document on the transaction (prototype default PD-21) in place of the
planned party, payment and allocation tables; owner name and premium are copied to columns for searching and sorting.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class TxStatus(StrEnum):  # working model, PD-01 (DEC-04, Q-02)
    PENDING = "pending"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    TRANSMITTED = "transmitted"
    CLOSED = "closed"
    DELETED = "deleted"


class TxType(StrEnum):
    NEW_BUSINESS = "new_business"
    SUBSEQUENT_PREMIUM = "subsequent_premium"  # Phase 2 wizard (LA-TXN-07); kept for the model


class Transaction(TenantScoped, Base):
    __tablename__ = "annx_transaction"
    __table_args__ = (UniqueConstraint("tenant_id", "idempotency_key"),
                      Index("uq_annx_transaction_confirmation", "tenant_id", "confirmation_number", unique=True))

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    environment: Mapped[str] = mapped_column(String(16))
    transaction_type: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(16), index=True)
    rep_user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    business_unit_id: Mapped[str] = mapped_column(ForeignKey("annx_business_unit.id"), index=True)
    state: Mapped[str] = mapped_column(String(2))
    carrier_code: Mapped[str] = mapped_column(String(32))
    carrier_product_code: Mapped[str] = mapped_column(String(40))
    product_profile_id: Mapped[str] = mapped_column(String(36))  # the carrier's profile (another tenant)
    product_version: Mapped[str] = mapped_column(String(20))
    product_name: Mapped[str] = mapped_column(String(200))
    product_type: Mapped[str] = mapped_column(String(16))
    data: Mapped[dict] = mapped_column(default=dict)  # wizard sections (PD-21)
    data_version: Mapped[int] = mapped_column(default=1)  # raised by every save (validation compares it, PD-05)
    last_section: Mapped[str] = mapped_column(String(24), default="plan")
    owner_name: Mapped[str] = mapped_column(String(200), default="")
    premium: Mapped[float | None] = mapped_column(default=None)
    confirmation_number: Mapped[str | None] = mapped_column(String(20), default=None)
    suitability_score: Mapped[int | None] = mapped_column(default=None)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), default=None)
    updated_at: Mapped[datetime] = mapped_column()
    # submission and review (migration 0008)
    submitted_at: Mapped[datetime | None] = mapped_column(default=None)
    submitted_by: Mapped[str | None] = mapped_column(String(36), default=None)
    submitted_run_id: Mapped[str | None] = mapped_column(String(36), default=None)
    review_stop_id: Mapped[str | None] = mapped_column(String(36), default=None)
    returned_at: Mapped[datetime | None] = mapped_column(default=None)  # last decline: validate again before submit
    # simulated transmission and carrier rejects (migration 0009, PD-07)
    transmitted_at: Mapped[datetime | None] = mapped_column(default=None)
    outbound_file_id: Mapped[str | None] = mapped_column(String(36), default=None)
    rejected_at: Mapped[datetime | None] = mapped_column(default=None)
    reject_code: Mapped[str | None] = mapped_column(String(20), default=None)
    reject_reason: Mapped[str | None] = mapped_column(String(500), default=None)
    updated_by: Mapped[str | None] = mapped_column(String(36), default=None)  # latest change (migration 0014)


class TxEvent(TenantScoped, Base):
    """The transaction timeline: every change with who and when."""

    __tablename__ = "annx_tx_event"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("annx_transaction.id"), index=True)
    position: Mapped[int] = mapped_column(default=0)
    kind: Mapped[str] = mapped_column(String(32))  # created | saved | deleted | …
    detail: Mapped[dict] = mapped_column(default=dict)
    actor_id: Mapped[str | None] = mapped_column(String(36), default=None)


class AttemptKind(StrEnum):
    SUBMIT = "submit"
    TRANSMISSION = "transmission"
    CARRIER_REJECT = "carrier_reject"


class SubmissionAttempt(TenantScoped, Base):
    """Each submission and transmission attempt with its outcome, correlated with the request (migration 0014;
    PRD gap assessment BR-07, DD-03). Refused submissions are not stored here: the request is rolled back; its
    correlation ID is in the request log."""

    __tablename__ = "annx_submission_attempt"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("annx_transaction.id"), index=True)
    kind: Mapped[str] = mapped_column(String(24))
    outcome: Mapped[str] = mapped_column(String(24))  # accepted | sent_to_review | repeated | transmitted | rejected
    correlation_id: Mapped[str | None] = mapped_column(String(64), default=None)
    idempotency_key: Mapped[str | None] = mapped_column(String(80), default=None)
    reference: Mapped[str | None] = mapped_column(String(200), default=None)  # confirmation number, file, reject code
    detail: Mapped[str | None] = mapped_column(String(500), default=None)
    actor_id: Mapped[str | None] = mapped_column(String(36), default=None)


class UserSetting(TenantScoped, Base):
    """A per-user screen setting, e.g. Status of Business columns (LA-SOB-03)."""

    __tablename__ = "annx_user_setting"
    __table_args__ = (UniqueConstraint("user_id", "key"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    key: Mapped[str] = mapped_column(String(64))
    value: Mapped[dict] = mapped_column(default=dict)
