"""Life product catalogue and the origin of life cases created from it (PRD gap assessment, Phase 3).

Additive only: two new tables. Existing rows, including LifeAnnx's own cases, are not changed.

Revision ID: 0015
Revises: 0014
Create Date: 2026-10-28
"""

import sqlalchemy as sa
from alembic import op

from app.core.db import UTCDateTime

revision = "0015"
down_revision = "0014"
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
        "annx_life_product",
        *_base(),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("carrier_name", sa.String(200), nullable=False),
        sa.Column("product_type", sa.String(16), nullable=False),
        sa.Column("illustration_version", sa.String(40), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_by", sa.String(36), nullable=True),
        sa.Column("retired_at", sa.Date(), nullable=True),
        sa.UniqueConstraint("tenant_id", "code", "version", name="uq_annx_life_product_version"),
    )
    op.create_table(
        "annx_life_case_origin",
        *_base(),
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id"), nullable=False, unique=True),
        sa.Column("product_id", sa.String(36), sa.ForeignKey("annx_life_product.id"), nullable=False),
        sa.Column("product_code", sa.String(40), nullable=False),
        sa.Column("product_version", sa.Integer(), nullable=False),
        sa.Column("idempotency_key", sa.String(80), nullable=True),
        sa.Column("created_by", sa.String(36), nullable=True),
        sa.UniqueConstraint("tenant_id", "idempotency_key", name="uq_annx_life_case_idempotency"),
    )


def downgrade() -> None:
    op.drop_table("annx_life_case_origin")
    op.drop_table("annx_life_product")
