"""Transactions, transaction timeline and per-user settings.

Revision ID: 0006
Revises: 0005
Create Date: 2026-10-27
"""

import sqlalchemy as sa
from alembic import op

from app.core.db import JSONType, UTCDateTime

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def _base() -> list[sa.Column]:
    return [
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "annx_transaction",
        *_base(),
        sa.Column("environment", sa.String(16), nullable=False),
        sa.Column("transaction_type", sa.String(24), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, index=True),
        sa.Column("rep_user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("business_unit_id", sa.String(36), sa.ForeignKey("annx_business_unit.id"), nullable=False,
                  index=True),
        sa.Column("state", sa.String(2), nullable=False),
        sa.Column("carrier_code", sa.String(32), nullable=False),
        sa.Column("carrier_product_code", sa.String(40), nullable=False),
        sa.Column("product_profile_id", sa.String(36), nullable=False),
        sa.Column("product_version", sa.String(20), nullable=False),
        sa.Column("product_name", sa.String(200), nullable=False),
        sa.Column("product_type", sa.String(16), nullable=False),
        sa.Column("data", JSONType, nullable=False),
        sa.Column("data_version", sa.Integer(), nullable=False),
        sa.Column("last_section", sa.String(24), nullable=False),
        sa.Column("owner_name", sa.String(200), nullable=False, server_default=""),
        sa.Column("premium", sa.Float(), nullable=True),
        sa.Column("confirmation_number", sa.String(20), nullable=True),
        sa.Column("suitability_score", sa.Integer(), nullable=True),
        sa.Column("idempotency_key", sa.String(80), nullable=True),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_annx_transaction_idempotency"),
    )
    op.create_table(
        "annx_tx_event",
        *_base(),
        sa.Column("transaction_id", sa.String(36), sa.ForeignKey("annx_transaction.id"), nullable=False, index=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("detail", JSONType, nullable=False),
        sa.Column("actor_id", sa.String(36), nullable=True),
    )
    op.create_table(
        "annx_user_setting",
        *_base(),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("value", JSONType, nullable=False),
        sa.UniqueConstraint("user_id", "key", name="uq_annx_user_setting"),
    )


def downgrade() -> None:
    for name in ("annx_user_setting", "annx_tx_event", "annx_transaction"):
        op.drop_table(name)
