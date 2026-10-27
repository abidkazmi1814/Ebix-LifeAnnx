from datetime import datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class AIJob(TenantScoped, Base):
    """One asynchronous AI task and its output. The output is advisory until a person accepts it."""

    __tablename__ = "ai_jobs"

    task: Mapped[str] = mapped_column(String(32))
    subject_type: Mapped[str] = mapped_column(String(16))  # rule_run | bi_review
    subject_id: Mapped[str] = mapped_column(String(36), index=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="queued")  # queued|running|succeeded|fallback|failed
    provider: Mapped[str | None] = mapped_column(String(16), default=None)
    model: Mapped[str | None] = mapped_column(String(64), default=None)
    template_version: Mapped[str | None] = mapped_column(String(48), default=None)
    attempts: Mapped[int] = mapped_column(default=0)
    latency_ms: Mapped[int | None] = mapped_column(default=None)
    prompt_sha256: Mapped[str | None] = mapped_column(String(64), default=None)
    input_fields: Mapped[list] = mapped_column(default=list)
    result: Mapped[dict | None] = mapped_column(default=None)
    errors: Mapped[list] = mapped_column(default=list)
    requested_by: Mapped[str] = mapped_column(String(36))
    started_at: Mapped[datetime | None] = mapped_column(default=None)
    finished_at: Mapped[datetime | None] = mapped_column(default=None)
    disposition: Mapped[str | None] = mapped_column(String(16), default=None)  # accepted | dismissed
    disposition_reason: Mapped[str | None] = mapped_column(Text, default=None)
    disposed_by: Mapped[str | None] = mapped_column(String(36), default=None)
    disposed_at: Mapped[datetime | None] = mapped_column(default=None)
