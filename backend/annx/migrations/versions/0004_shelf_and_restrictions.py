"""Distributor shelf and restrictions: product activations, shelf settings, restriction versions.

Revision ID: 0004
Revises: 0003
Create Date: 2026-10-27
"""

import sqlalchemy as sa
from alembic import op

from app.core.db import JSONType, UTCDateTime

revision = "0004"
down_revision = "0003"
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
        "annx_product_activation",
        *_base(),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("environment", sa.String(16), nullable=False),
        sa.Column("carrier_code", sa.String(32), nullable=False),
        sa.Column("carrier_product_code", sa.String(40), nullable=False),
        sa.Column("business_unit_id", sa.String(36), sa.ForeignKey("annx_business_unit.id"), nullable=True),
        sa.Column("state", sa.String(8), nullable=False),
        sa.Column("mode", sa.String(10), nullable=False),
        sa.Column("approved_by", sa.String(36), nullable=True),
        sa.Column("note", sa.String(300), nullable=False, server_default=""),
    )
    op.create_index("ix_annx_product_activation_key", "annx_product_activation",
                    ["tenant_id", "environment", "carrier_code", "carrier_product_code"])
    op.create_table(
        "annx_shelf_setting",
        *_base(),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("environment", sa.String(16), nullable=False),
        sa.Column("auto_activate", sa.Boolean(), nullable=False),
        sa.Column("changed_by", sa.String(36), nullable=True),
    )
    op.create_table(
        "annx_restriction",
        *_base(),
        sa.Column("series_id", sa.String(36), nullable=False, index=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("level", sa.String(16), nullable=False),
        sa.Column("restriction_type", sa.String(24), nullable=False),
        sa.Column("target_carrier_code", sa.String(32), nullable=True),
        sa.Column("target_product_code", sa.String(40), nullable=True),
        sa.Column("values", JSONType, nullable=False),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("ended", sa.Boolean(), nullable=False),
        sa.Column("note", sa.String(300), nullable=False, server_default=""),
        sa.Column("created_by", sa.String(36), nullable=True),
        sa.UniqueConstraint("series_id", "version", name="uq_annx_restriction_version"),
    )


def downgrade() -> None:
    op.drop_table("annx_restriction")
    op.drop_table("annx_shelf_setting")
    op.drop_index("ix_annx_product_activation_key", table_name="annx_product_activation")
    op.drop_table("annx_product_activation")
