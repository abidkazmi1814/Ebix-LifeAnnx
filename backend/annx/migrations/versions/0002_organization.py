"""Organization: business-unit hierarchy, roles composed of actions, user role assignments, user profiles.

Revision ID: 0002
Revises: 0001
Create Date: 2026-10-27
"""

import sqlalchemy as sa
from alembic import op

from app.core.db import UTCDateTime

revision = "0002"
down_revision = "0001"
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
        "annx_business_unit",
        *_base(),
        sa.Column("parent_id", sa.String(36), sa.ForeignKey("annx_business_unit.id"), nullable=True, index=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("code", sa.String(32), nullable=False),
        sa.UniqueConstraint("tenant_id", "code", name="uq_annx_business_unit_code"),
    )
    op.create_table(
        "annx_role",
        *_base(),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.String(300), nullable=False, server_default=""),
        sa.UniqueConstraint("tenant_id", "name", name="uq_annx_role_name"),
    )
    op.create_table(
        "annx_role_action",
        *_base(),
        sa.Column("role_id", sa.String(36), sa.ForeignKey("annx_role.id"), nullable=False, index=True),
        sa.Column("action", sa.String(64), nullable=False),
        sa.UniqueConstraint("role_id", "action", name="uq_annx_role_action"),
    )
    op.create_table(
        "annx_user_role",
        *_base(),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False, index=True),
        sa.Column("role_id", sa.String(36), sa.ForeignKey("annx_role.id"), nullable=False, index=True),
        sa.Column("business_unit_id", sa.String(36), sa.ForeignKey("annx_business_unit.id"), nullable=True),
        sa.UniqueConstraint("user_id", "role_id", "business_unit_id", name="uq_annx_user_role"),
    )
    op.create_table(
        "annx_user_profile",
        *_base(),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False, unique=True),
        sa.Column("persona", sa.String(100), nullable=False, server_default=""),
        sa.Column("home_unit_id", sa.String(36), sa.ForeignKey("annx_business_unit.id"), nullable=True),
    )


def downgrade() -> None:
    for name in ("annx_user_profile", "annx_user_role", "annx_role_action", "annx_role", "annx_business_unit"):
        op.drop_table(name)
