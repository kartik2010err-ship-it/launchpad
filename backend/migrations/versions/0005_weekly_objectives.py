"""weekly objectives

Additive only: one new table, nothing existing is changed.

Revision ID: 0005
Revises: 0004
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "weekly_objectives",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("text", sa.String(length=300), nullable=False),
        sa.Column("done_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("weekly_objectives", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_weekly_objectives_project_id"), ["project_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_weekly_objectives_week_start"), ["week_start"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("weekly_objectives", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_weekly_objectives_week_start"))
        batch_op.drop_index(batch_op.f("ix_weekly_objectives_project_id"))
    op.drop_table("weekly_objectives")
