"""Submission fields on transactions, review decisions, notification outbox.

Revision ID: 0008
Revises: 0007
Create Date: 2026-10-27
"""

import sqlalchemy as sa
from alembic import op

from app.core.db import UTCDateTime

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def _base() -> list[sa.Column]:
    return [
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
    ]


def upgrade() -> None:
    # Plain ADD COLUMN and a unique index: no table rebuild, so existing rows and foreign keys are untouched.
    for col in (sa.Column("submitted_at", UTCDateTime(), nullable=True),
                sa.Column("submitted_by", sa.String(36), nullable=True),
                sa.Column("submitted_run_id", sa.String(36), nullable=True),
                sa.Column("review_stop_id", sa.String(36), nullable=True),
                sa.Column("returned_at", UTCDateTime(), nullable=True)):
        op.add_column("annx_transaction", col)
    op.create_index("uq_annx_transaction_confirmation", "annx_transaction", ["tenant_id", "confirmation_number"],
                    unique=True)
    op.create_table(
        "annx_review_decision",
        *_base(),
        sa.Column("transaction_id", sa.String(36), sa.ForeignKey("annx_transaction.id"), nullable=False, index=True),
        sa.Column("review_stop_id", sa.String(36), nullable=True),
        sa.Column("validation_run_id", sa.String(36), nullable=True),
        sa.Column("outcome", sa.String(10), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("reviewer_id", sa.String(36), nullable=False),
    )
    op.create_table(
        "annx_notification",
        *_base(),
        sa.Column("recipient_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("recipient_email", sa.String(320), nullable=False),
        sa.Column("channel", sa.String(8), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("subject", sa.String(300), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("transaction_id", sa.String(36), nullable=True, index=True),
        sa.Column("read", sa.Boolean(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("annx_notification")
    op.drop_table("annx_review_decision")
    op.drop_index("uq_annx_transaction_confirmation", table_name="annx_transaction")
    for col in ("returned_at", "review_stop_id", "submitted_run_id", "submitted_by", "submitted_at"):
        op.drop_column("annx_transaction", col)  # SQLite 3.35+ drops a column in place
