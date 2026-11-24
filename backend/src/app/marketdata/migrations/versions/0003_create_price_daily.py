"""create the price_daily table

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "price_daily",
        sa.Column("symbol_id", sa.Uuid(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("adjusted_close", sa.Numeric(18, 4), nullable=False),
        sa.PrimaryKeyConstraint("symbol_id", "day", name="price_daily_pkey"),
        schema="marketdata",
    )


def downgrade() -> None:
    op.drop_table("price_daily", schema="marketdata")
