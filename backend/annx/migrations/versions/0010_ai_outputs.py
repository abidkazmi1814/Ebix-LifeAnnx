"""AI outputs (NIGO explanation, suitability documentation review).

Revision ID: 0010
Revises: 0009
Create Date: 2026-10-27
"""

import sqlalchemy as sa
from alembic import op

from app.core.db import JSONType, UTCDateTime

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "annx_ai_output",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("transaction_id", sa.String(36), sa.ForeignKey("annx_transaction.id"), nullable=False, index=True),
        sa.Column("task", sa.String(32), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("generated_by", sa.String(16), nullable=True),
        sa.Column("label", sa.String(300), nullable=False),
        sa.Column("output", JSONType, nullable=False),
        sa.Column("provider", sa.String(16), nullable=False),
        sa.Column("model", sa.String(80), nullable=False),
        sa.Column("prompt_version", sa.String(40), nullable=False),
        sa.Column("prompt_sha256", sa.String(64), nullable=False),
        sa.Column("input_sha256", sa.String(64), nullable=False),
        sa.Column("validation_run_id", sa.String(36), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("errors", JSONType, nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("requested_by", sa.String(36), nullable=False),
        sa.Column("disposition", sa.String(10), nullable=True),
        sa.Column("disposition_reason", sa.String(1000), nullable=False),
        sa.Column("disposed_by", sa.String(36), nullable=True),
        sa.Column("disposed_at", UTCDateTime(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("annx_ai_output")
