"""Carrier product onboarding: profile messages, product and distributor profiles, links, status history.

Revision ID: 0003
Revises: 0002
Create Date: 2026-10-27
"""

import sqlalchemy as sa
from alembic import op

from app.core.db import JSONType, UTCDateTime

revision = "0003"
down_revision = "0002"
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
        "annx_profile_message",
        *_base(),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("environment", sa.String(16), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("uploaded_by", sa.String(36), nullable=False),
        sa.Column("errors", JSONType, nullable=False),
        sa.Column("summary", JSONType, nullable=False),
    )
    op.create_table(
        "annx_distributor_profile",
        *_base(),
        sa.Column("message_id", sa.String(36), sa.ForeignKey("annx_profile_message.id"), nullable=True),
        sa.Column("environment", sa.String(16), nullable=False),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("version", sa.String(20), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("distributor_partner_code", sa.String(32), nullable=False, index=True),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("validation_errors", JSONType, nullable=False),
        sa.Column("activated_at", UTCDateTime(), nullable=True),
        sa.Column("activated_by", sa.String(36), nullable=True),
        sa.Column("promoted_from_id", sa.String(36), nullable=True),
    )
    op.create_table(
        "annx_product_profile",
        *_base(),
        sa.Column("message_id", sa.String(36), sa.ForeignKey("annx_profile_message.id"), nullable=True),
        sa.Column("environment", sa.String(16), nullable=False),
        sa.Column("carrier_product_code", sa.String(40), nullable=False),
        sa.Column("version", sa.String(20), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("product_type", sa.String(16), nullable=False),
        sa.Column("definition", JSONType, nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("validation_errors", JSONType, nullable=False),
        sa.Column("scheduled_activation", sa.Date(), nullable=True),
        sa.Column("activated_at", UTCDateTime(), nullable=True),
        sa.Column("activated_by", sa.String(36), nullable=True),
        sa.Column("promoted_from_id", sa.String(36), nullable=True),
    )
    op.create_table(
        "annx_profile_link",
        *_base(),
        sa.Column("product_profile_id", sa.String(36), sa.ForeignKey("annx_product_profile.id"), nullable=False,
                  index=True),
        sa.Column("distributor_profile_id", sa.String(36), sa.ForeignKey("annx_distributor_profile.id"),
                  nullable=False, index=True),
        sa.UniqueConstraint("product_profile_id", "distributor_profile_id", name="uq_annx_profile_link"),
    )
    op.create_table(
        "annx_profile_status_history",
        *_base(),
        sa.Column("subject_type", sa.String(24), nullable=False),
        sa.Column("subject_id", sa.String(36), nullable=False, index=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("from_status", sa.String(24), nullable=True),
        sa.Column("to_status", sa.String(24), nullable=False),
        sa.Column("actor_id", sa.String(36), nullable=True),
        sa.Column("note", sa.String(300), nullable=False, server_default=""),
    )


def downgrade() -> None:
    for name in ("annx_profile_status_history", "annx_profile_link", "annx_product_profile",
                 "annx_distributor_profile", "annx_profile_message"):
        op.drop_table(name)
