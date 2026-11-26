"""create valuation.label_board (current label per Symbol, additive)

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

SCHEMA = "valuation"


def upgrade() -> None:
    op.create_table(
        "label_board",
        sa.Column("symbol_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.String(), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("period", sa.String(), nullable=False),
        sa.Column("last_price_date", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("symbol_id", name="label_board_pkey"),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("label_board", schema=SCHEMA)
