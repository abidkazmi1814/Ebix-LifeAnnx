"""Simulated transmission: outbound files, inbound reject files, rejects; transmission and reject fields on
transactions.

Revision ID: 0009
Revises: 0008
Create Date: 2026-10-27
"""

import sqlalchemy as sa
from alembic import op

from app.core.db import JSONType, UTCDateTime

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

TX_COLUMNS = ("transmitted_at", "outbound_file_id", "rejected_at", "reject_code", "reject_reason")


def _base() -> list[sa.Column]:
    return [
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
    ]


def upgrade() -> None:
    # plain ADD COLUMN (no table rebuild; see migration 0008)
    for col in (sa.Column("transmitted_at", UTCDateTime(), nullable=True),
                sa.Column("outbound_file_id", sa.String(36), nullable=True),
                sa.Column("rejected_at", UTCDateTime(), nullable=True),
                sa.Column("reject_code", sa.String(20), nullable=True),
                sa.Column("reject_reason", sa.String(500), nullable=True)):
        op.add_column("annx_transaction", col)
    op.create_table(
        "annx_outbound_file",
        *_base(),
        sa.Column("run_id", sa.String(36), nullable=False, index=True),
        sa.Column("filename", sa.String(200), nullable=False),
        sa.Column("carrier_code", sa.String(32), nullable=False),
        sa.Column("distributor_code", sa.String(32), nullable=False),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("path", sa.String(500), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=True),
    )
    op.create_table(
        "annx_inbound_file",
        *_base(),
        sa.Column("filename", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("matched", sa.Integer(), nullable=False),
        sa.Column("problems", JSONType, nullable=False),
        sa.Column("uploaded_by", sa.String(36), nullable=True),
    )
    op.create_table(
        "annx_reject",
        *_base(),
        sa.Column("transaction_id", sa.String(36), sa.ForeignKey("annx_transaction.id"), nullable=False, index=True),
        sa.Column("inbound_file_id", sa.String(36), nullable=False, index=True),
        sa.Column("reason_code", sa.String(20), nullable=False),
        sa.Column("reason", sa.String(500), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("annx_reject")
    op.drop_table("annx_inbound_file")
    op.drop_table("annx_outbound_file")
    for col in reversed(TX_COLUMNS):
        op.drop_column("annx_transaction", col)
