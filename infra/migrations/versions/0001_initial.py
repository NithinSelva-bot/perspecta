"""Initial schema: audits + persona_results (Step 4).

Matches infra/app/models.py. The existence checks make this first migration
idempotent against databases whose tables were created by the Step 3
create_all safety net, so `alembic upgrade head` is safe on both fresh
and pre-existing local databases (and at container start in production).
Future migrations should use plain DDL.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-11
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "audits" not in existing:
        op.create_table(
            "audits",
            sa.Column("audit_id", sa.String(length=36), nullable=False),
            sa.Column("url", sa.String(length=2048), nullable=False),
            sa.Column("task", sa.String(length=1024), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("axe_violations", sa.JSON(), nullable=False),
            sa.PrimaryKeyConstraint("audit_id"),
        )

    if "persona_results" not in existing:
        op.create_table(
            "persona_results",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("audit_id", sa.String(length=36), nullable=False),
            sa.Column("persona", sa.String(length=32), nullable=False),
            sa.Column("status", sa.String(length=16), nullable=False),
            sa.Column("steps", sa.JSON(), nullable=False),
            sa.Column("failure", sa.JSON(), nullable=True),
            sa.Column("video_url", sa.String(length=2048), nullable=True),
            sa.Column("duration_s", sa.Float(), nullable=False),
            sa.Column("tokens", sa.Integer(), nullable=False),
            sa.Column("cost_usd", sa.Float(), nullable=False),
            sa.ForeignKeyConstraint(["audit_id"], ["audits.audit_id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index(
            "ix_persona_results_audit_id", "persona_results", ["audit_id"], unique=False
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing = set(inspector.get_table_names())

    if "persona_results" in existing:
        indexes = {ix["name"] for ix in inspector.get_indexes("persona_results")}
        if "ix_persona_results_audit_id" in indexes:
            op.drop_index("ix_persona_results_audit_id", table_name="persona_results")
        op.drop_table("persona_results")
    if "audits" in existing:
        op.drop_table("audits")
