"""Which businesses each user may open: life (LifeAnnx) and annuity (Annx) — plan U1, decision D-3.

Backfills annuity access for every existing user of an Annx partner, so nobody loses access they had.

Revision ID: 0013
Revises: 0012
Create Date: 2026-10-28
"""

import uuid
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

from app.core.db import UTCDateTime

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    table = op.create_table(
        "annx_business_access",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("business", sa.String(16), nullable=False),
        sa.Column("granted_by", sa.String(36), nullable=True),
        sa.UniqueConstraint("user_id", "business", name="uq_annx_business_access"),
    )
    bind = op.get_bind()
    rows = bind.execute(sa.text(
        "SELECT u.id, u.tenant_id FROM users u JOIN annx_partner_profile p ON p.tenant_id = u.tenant_id")).all()
    now = datetime.now(UTC)
    op.bulk_insert(table, [{"id": str(uuid.uuid4()), "tenant_id": t, "created_at": now, "user_id": u,
                            "business": "annuity", "granted_by": None} for u, t in rows])


def downgrade() -> None:
    op.drop_table("annx_business_access")
