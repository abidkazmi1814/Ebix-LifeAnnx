"""Submission attempts and the latest editor of a transaction (PRD gap assessment, Phase 1: BR-07, DD-02, DD-03).

Additive only: a new table and a new nullable column. Existing rows are not changed; updated_by stays empty until a
transaction changes again.

Revision ID: 0014
Revises: 0013
Create Date: 2026-10-28
"""

import sqlalchemy as sa
from alembic import op

from app.core.db import UTCDateTime

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "annx_submission_attempt",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("transaction_id", sa.String(36), sa.ForeignKey("annx_transaction.id"), nullable=False, index=True),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("outcome", sa.String(24), nullable=False),
        sa.Column("correlation_id", sa.String(64), nullable=True),
        sa.Column("idempotency_key", sa.String(80), nullable=True),
        sa.Column("reference", sa.String(200), nullable=True),
        sa.Column("detail", sa.String(500), nullable=True),
        sa.Column("actor_id", sa.String(36), nullable=True),
    )
    op.add_column("annx_transaction", sa.Column("updated_by", sa.String(36), nullable=True))


def downgrade() -> None:
    op.drop_column("annx_transaction", "updated_by")
    op.drop_table("annx_submission_attempt")
