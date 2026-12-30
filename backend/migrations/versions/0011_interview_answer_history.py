"""interview answers can be edited: earlier versions, rounds, and when inputs changed

Additive only: one new table and two new nullable columns. Nothing existing is
changed or removed.

Revision ID: 0011
Revises: 0010
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "interview_answer_versions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("turn_id", sa.Integer(), nullable=False),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=False),
        sa.Column("written_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["turn_id"], ["interview_turns.id"]),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    with op.batch_alter_table("interview_answer_versions", schema=None) as batch_op:
        batch_op.create_index(batch_op.f("ix_interview_answer_versions_turn_id"), ["turn_id"], unique=False)
        batch_op.create_index(batch_op.f("ix_interview_answer_versions_project_id"), ["project_id"], unique=False)
    with op.batch_alter_table("interview_turns", schema=None) as batch_op:
        batch_op.add_column(sa.Column("round_number", sa.Integer(), nullable=True))
    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.add_column(sa.Column("inputs_changed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("projects", schema=None) as batch_op:
        batch_op.drop_column("inputs_changed_at")
    with op.batch_alter_table("interview_turns", schema=None) as batch_op:
        batch_op.drop_column("round_number")
    with op.batch_alter_table("interview_answer_versions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_interview_answer_versions_project_id"))
        batch_op.drop_index(batch_op.f("ix_interview_answer_versions_turn_id"))
    op.drop_table("interview_answer_versions")
