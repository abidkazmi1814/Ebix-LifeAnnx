"""Suitability questions, question groups, review stops and their change history.

Revision ID: 0005
Revises: 0004
Create Date: 2026-10-27
"""

import sqlalchemy as sa
from alembic import op

from app.core.db import JSONType, UTCDateTime

revision = "0005"
down_revision = "0004"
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
        "annx_question_group",
        *_base(),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("threshold", sa.Integer(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.UniqueConstraint("tenant_id", "code", name="uq_annx_question_group_code"),
    )
    op.create_table(
        "annx_question",
        *_base(),
        sa.Column("group_id", sa.String(36), sa.ForeignKey("annx_question_group.id"), nullable=False, index=True),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("help_text", sa.String(500), nullable=False, server_default=""),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("options", JSONType, nullable=False),
        sa.Column("required", sa.Boolean(), nullable=False),
        sa.Column("display_condition", JSONType, nullable=True),
        sa.Column("required_condition", JSONType, nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.UniqueConstraint("tenant_id", "code", name="uq_annx_question_code"),
    )
    op.create_table(
        "annx_review_stop",
        *_base(),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("description", sa.String(500), nullable=False, server_default=""),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.UniqueConstraint("tenant_id", "code", name="uq_annx_review_stop_code"),
    )
    op.create_table(
        "annx_config_history",
        *_base(),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("entity_type", sa.String(24), nullable=False),
        sa.Column("entity_id", sa.String(36), nullable=False, index=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("snapshot", JSONType, nullable=False),
        sa.Column("changed_by", sa.String(36), nullable=True),
        sa.Column("note", sa.String(300), nullable=False, server_default=""),
    )


def downgrade() -> None:
    for name in ("annx_config_history", "annx_review_stop", "annx_question", "annx_question_group"):
        op.drop_table(name)
