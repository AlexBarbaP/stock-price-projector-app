"""add valuation.label_board.announced_label (the label last told to the owner, additive)

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

SCHEMA = "valuation"


def upgrade() -> None:
    op.add_column(
        "label_board", sa.Column("announced_label", sa.String(), nullable=True), schema=SCHEMA
    )


def downgrade() -> None:
    op.drop_column("label_board", "announced_label", schema=SCHEMA)
