"""Simulated DTCC/NSCC file exchange (SPEC §2, §3.1, §9; INT-02, INT-04; LA-TRN-01, -04, -05; PD-07, PD-10, PD-26).

No network calls: outbound application files are written to a local folder and kept here; reject files are
uploaded by the platform operator. Migration 0009.
"""

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class OutboundFile(TenantScoped, Base):
    """One application file for one distributor and one carrier in a transmission run (tenant = distributor)."""

    __tablename__ = "annx_outbound_file"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    run_id: Mapped[str] = mapped_column(String(36), index=True)
    filename: Mapped[str] = mapped_column(String(200))
    carrier_code: Mapped[str] = mapped_column(String(32))
    distributor_code: Mapped[str] = mapped_column(String(32))
    record_count: Mapped[int] = mapped_column()
    content: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    path: Mapped[str] = mapped_column(String(500))  # where it was written on disk
    created_by: Mapped[str | None] = mapped_column(String(36), default=None)


class InboundFile(TenantScoped, Base):
    """An uploaded reject file (tenant = the platform operator's tenant, which received it)."""

    __tablename__ = "annx_inbound_file"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    filename: Mapped[str] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(16))  # processed | failed
    matched: Mapped[int] = mapped_column(default=0)
    problems: Mapped[list] = mapped_column(default=list)  # records that could not be applied, file errors
    uploaded_by: Mapped[str | None] = mapped_column(String(36), default=None)


class Reject(TenantScoped, Base):
    """A carrier reject applied to a transmitted transaction (tenant = distributor)."""

    __tablename__ = "annx_reject"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("annx_transaction.id"), index=True)
    inbound_file_id: Mapped[str] = mapped_column(String(36), index=True)
    reason_code: Mapped[str] = mapped_column(String(20))
    reason: Mapped[str] = mapped_column(String(500))
