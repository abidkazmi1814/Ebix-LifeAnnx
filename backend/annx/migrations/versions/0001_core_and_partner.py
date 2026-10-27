"""Reused LifeAnnx core tables and the Annx partner profile.

The core tables (tenants, users, api_keys, audit_events) are created from the LifeAnnx models themselves, so the Annx
development database has the same schema as LifeAnnx for them. Annx tables are written out explicitly.

Revision ID: 0001
Revises:
Create Date: 2026-10-27
"""

import sqlalchemy as sa
from alembic import op

import app.modules.audit.models  # noqa: F401  (register tables on the shared metadata)
import app.modules.identity.models  # noqa: F401
from app.core.db import Base, UTCDateTime

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

CORE_TABLES = ["tenants", "users", "api_keys", "audit_events"]  # creation order (foreign keys)


def upgrade() -> None:
    bind = op.get_bind()
    for name in CORE_TABLES:
        Base.metadata.tables[name].create(bind, checkfirst=False)
    op.create_table(
        "annx_partner_profile",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False, unique=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("partner_type", sa.String(16), nullable=False),
        sa.Column("partner_code", sa.String(32), nullable=False, unique=True),
    )
    op.create_index("ix_annx_partner_profile_tenant_id", "annx_partner_profile", ["tenant_id"])


def downgrade() -> None:
    op.drop_index("ix_annx_partner_profile_tenant_id", table_name="annx_partner_profile")
    op.drop_table("annx_partner_profile")
    bind = op.get_bind()
    for name in reversed(CORE_TABLES):
        Base.metadata.tables[name].drop(bind, checkfirst=False)
