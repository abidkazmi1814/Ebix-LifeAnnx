"""Validation runs, generated documents and attachments.

Revision ID: 0007
Revises: 0006
Create Date: 2026-10-27
"""

import sqlalchemy as sa
from alembic import op

from app.core.db import JSONType, UTCDateTime

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def _base() -> list[sa.Column]:
    return [
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("tenant_id", sa.String(36), sa.ForeignKey("tenants.id"), nullable=False, index=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("transaction_id", sa.String(36), sa.ForeignKey("annx_transaction.id"), nullable=False, index=True),
    ]


def upgrade() -> None:
    op.create_table(
        "annx_validation_run",
        *_base(),
        sa.Column("data_version", sa.Integer(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("errors", JSONType, nullable=False),
        sa.Column("warnings", JSONType, nullable=False),
        sa.Column("suitability_score", sa.Integer(), nullable=False),
        sa.Column("review_required", sa.Boolean(), nullable=False),
        sa.Column("review", JSONType, nullable=False),
        sa.Column("rule_versions", JSONType, nullable=False),
        sa.Column("facts_hash", sa.String(64), nullable=False),
        sa.Column("validated_on", sa.String(10), nullable=False),
        sa.Column("actor_id", sa.String(36), nullable=True),
    )
    op.create_table(
        "annx_document",
        *_base(),
        sa.Column("validation_run_id", sa.String(36), sa.ForeignKey("annx_validation_run.id"), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("data_version", sa.Integer(), nullable=False),
        sa.Column("filename", sa.String(200), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
    )
    op.create_table(
        "annx_attachment",
        *_base(),
        sa.Column("requirement", sa.String(40), nullable=True),
        sa.Column("filename", sa.String(200), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.Column("uploaded_by", sa.String(36), nullable=True),
        sa.Column("removed", sa.Boolean(), nullable=False),
    )


def downgrade() -> None:
    for name in ("annx_attachment", "annx_document", "annx_validation_run"):
        op.drop_table(name)
