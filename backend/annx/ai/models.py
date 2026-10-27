"""AI outputs (SPEC FR-20, US-06, US-09, §11; LA-AI-01, -02, -06…12). Migration 0010.

One row per request: it is created Queued, filled by the background job (the client polls it, LA-AI-07), and then
accepted or dismissed with a reason by a person (LA-AI-06). It never changes any rule or validation result.
"""

from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class AIOutput(TenantScoped, Base):
    __tablename__ = "annx_ai_output"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    transaction_id: Mapped[str] = mapped_column(ForeignKey("annx_transaction.id"), index=True)
    task: Mapped[str] = mapped_column(String(32))  # nigo_explanation | documentation_review
    status: Mapped[str] = mapped_column(String(12))  # queued | succeeded | fallback | failed
    generated_by: Mapped[str | None] = mapped_column(String(16), default=None)  # ai | rules_fallback
    label: Mapped[str] = mapped_column(String(300), default="")
    output: Mapped[dict] = mapped_column(default=dict)
    provider: Mapped[str] = mapped_column(String(16), default="")
    model: Mapped[str] = mapped_column(String(80), default="")
    prompt_version: Mapped[str] = mapped_column(String(40), default="")
    prompt_sha256: Mapped[str] = mapped_column(String(64), default="")
    input_sha256: Mapped[str] = mapped_column(String(64), default="")  # of the masked input actually sent
    validation_run_id: Mapped[str | None] = mapped_column(String(36), default=None)
    attempts: Mapped[int] = mapped_column(default=0)
    errors: Mapped[list] = mapped_column(default=list)
    latency_ms: Mapped[int] = mapped_column(default=0)
    requested_by: Mapped[str] = mapped_column(String(36))
    disposition: Mapped[str | None] = mapped_column(String(10), default=None)  # accepted | dismissed
    disposition_reason: Mapped[str] = mapped_column(String(1000), default="")
    disposed_by: Mapped[str | None] = mapped_column(String(36), default=None)
    disposed_at: Mapped[datetime | None] = mapped_column(default=None)
