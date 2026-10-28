"""LifeAnnx life-insurance business tables in the unified Ebix LifeAnnx development database (plan U1).

Created from the LifeAnnx models themselves — as migration 0001 does for the core tables — so the schema is exactly
LifeAnnx's. LifeAnnx's own database and code are not changed. Downgrade removes these tables and their rows.

Revision ID: 0012
Revises: 0011
Create Date: 2026-10-28
"""

from alembic import op

import app.models  # noqa: F401  (registers every LifeAnnx table on the shared metadata)
from app.core.db import Base

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

# LifeAnnx domain tables; the core ones (tenants, users, api_keys, audit_events) already exist from 0001.
TABLES = ("cases", "case_events", "requirements", "tasks", "rule_sets", "rules", "rule_runs", "bi_reviews",
          "ai_jobs", "import_batches", "inbound_events", "dead_letters")


def _ordered() -> list:
    return [t for t in Base.metadata.sorted_tables if t.name in TABLES]  # parents before children


def upgrade() -> None:
    bind = op.get_bind()
    for table in _ordered():
        table.create(bind, checkfirst=False)


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(_ordered()):
        table.drop(bind, checkfirst=False)
