"""graphs made from uploaded CSV data

Additive only: one new table, nothing existing is changed.

Revision ID: 0007
Revises: 0006
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "project_graphs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("source_name", sa.String(length=200), nullable=True),
        sa.Column("columns", sa.JSON(), nullable=False),
        sa.Column("rows", sa.JSON(), nullable=False),
        sa.Column("x_column", sa.Integer(), nullable=False),
        sa.Column("y_columns", sa.JSON(), nullable=False),
        sa.Column("x_label", sa.String(length=100), nullable=True),
        sa.Column("y_label", sa.String(length=100), nullable=True),
        sa.Column("caption", sa.Text(), nullable=True),
        sa.Column("on_poster", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("project_graphs", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_project_graphs_project_id"), ["project_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("project_graphs", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_project_graphs_project_id"))
    op.drop_table("project_graphs")
