from sqlalchemy import ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class ImportBatch(TenantScoped, Base):
    __tablename__ = "import_batches"

    source: Mapped[str] = mapped_column(String(32), default="csv_status_events")
    filename: Mapped[str] = mapped_column(String(255), default="")
    rows_total: Mapped[int] = mapped_column(default=0)
    applied: Mapped[int] = mapped_column(default=0)
    duplicates: Mapped[int] = mapped_column(default=0)
    dead_lettered: Mapped[int] = mapped_column(default=0)
    created_by: Mapped[str] = mapped_column(String(36))


class InboundEvent(TenantScoped, Base):
    """Every applied inbound event. The unique dedupe key makes re-imports idempotent."""

    __tablename__ = "inbound_events"
    __table_args__ = (UniqueConstraint("tenant_id", "dedupe_key"),)

    batch_id: Mapped[str] = mapped_column(ForeignKey("import_batches.id"), index=True)
    dedupe_key: Mapped[str] = mapped_column(String(200))
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    event_type: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict] = mapped_column(default=dict)


class DeadLetter(TenantScoped, Base):
    """A row that could not be applied, kept with the reason so someone can fix and re-import it."""

    __tablename__ = "dead_letters"

    batch_id: Mapped[str] = mapped_column(ForeignKey("import_batches.id"), index=True)
    row_number: Mapped[int] = mapped_column()
    raw: Mapped[dict] = mapped_column(default=dict)
    error: Mapped[str] = mapped_column(Text)
    resolved: Mapped[bool] = mapped_column(default=False)
