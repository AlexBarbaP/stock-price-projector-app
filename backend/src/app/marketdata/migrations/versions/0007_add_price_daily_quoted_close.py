"""add the nullable quoted_close column to price_daily

Additive only: existing rows keep their adjusted close and get no Quoted close; the start-up
re-fetch fills it (ADR 0055).

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "price_daily",
        sa.Column("quoted_close", sa.Numeric(18, 4), nullable=True),
        schema="marketdata",
    )


def downgrade() -> None:
    op.drop_column("price_daily", "quoted_close", schema="marketdata")
