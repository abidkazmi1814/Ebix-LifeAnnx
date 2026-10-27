"""Validation runs, generated documents and attachments (SPEC FR-05, FR-08, §8, §9). Migration 0007.

File content is kept in the database in place of object storage (prototype), with its SHA-256.
"""

from sqlalchemy import ForeignKey, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class ValidationRun(TenantScoped, Base):
    """One validation of a transaction (LA-VAL-08): the result and the rule versions it used."""

    __tablename__ = "annx_validation_run"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("annx_transaction.id"), index=True)
    data_version: Mapped[int] = mapped_column()
    passed: Mapped[bool] = mapped_column()
    errors: Mapped[list] = mapped_column(default=list)
    warnings: Mapped[list] = mapped_column(default=list)
    suitability_score: Mapped[int] = mapped_column(default=0)
    review_required: Mapped[bool] = mapped_column(default=False)
    review: Mapped[dict] = mapped_column(default=dict)  # stop, reasons, group scores
    rule_versions: Mapped[dict] = mapped_column(default=dict)
    facts_hash: Mapped[str] = mapped_column(String(64))
    validated_on: Mapped[str] = mapped_column(String(10))  # the date restrictions were compared with (PD-12)
    actor_id: Mapped[str | None] = mapped_column(String(36), default=None)


class Document(TenantScoped, Base):
    """A generated PDF (LA-DOC-01…03). A later passing validation adds new rows; earlier ones are kept."""

    __tablename__ = "annx_document"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("annx_transaction.id"), index=True)
    validation_run_id: Mapped[str] = mapped_column(ForeignKey("annx_validation_run.id"))
    kind: Mapped[str] = mapped_column(String(24))  # application | transaction_detail | suitability | disclosure
    data_version: Mapped[int] = mapped_column()
    filename: Mapped[str] = mapped_column(String(200))
    content: Mapped[bytes] = mapped_column(LargeBinary)
    sha256: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column()


class Attachment(TenantScoped, Base):
    """An uploaded supporting document (LA-DOC-04), optionally meeting one of the case's requirements."""

    __tablename__ = "annx_attachment"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("annx_transaction.id"), index=True)
    requirement: Mapped[str | None] = mapped_column(String(40), default=None)
    filename: Mapped[str] = mapped_column(String(200))
    content_type: Mapped[str] = mapped_column(String(100))
    content: Mapped[bytes] = mapped_column(LargeBinary)
    sha256: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column()
    uploaded_by: Mapped[str | None] = mapped_column(String(36), default=None)
    removed: Mapped[bool] = mapped_column(default=False)  # removed attachments are kept (history)
