"""poster board arrangement

Additive only: one new nullable column on poster_drafts.

Revision ID: 0008
Revises: 0007
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("poster_drafts", schema=None) as batch_op:
        batch_op.add_column(sa.Column("board", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("poster_drafts", schema=None) as batch_op:
        batch_op.drop_column("board")
