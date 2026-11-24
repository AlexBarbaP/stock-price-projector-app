"""create the symbol table and the marketdata event tables

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

from app.platform.events.migration import create_event_tables, drop_event_tables

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "symbol",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("isin", sa.Text(), nullable=False),
        sa.Column("exchange", sa.Text(), nullable=False),
        sa.Column("ticker", sa.Text(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("currency", sa.Text(), nullable=False),
        sa.Column("first_trading_date", sa.Date(), nullable=True),
        sa.Column("backfill_state", sa.Text(), nullable=False),
        sa.Column("backfill_finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("isin", "exchange", "ticker", name="symbol_listing_key"),
        sa.CheckConstraint(
            "backfill_state IN ('pending', 'backfilling', 'complete', 'failed')",
            name="symbol_backfill_state_known",
        ),
        schema="marketdata",
    )
    create_event_tables("marketdata")


def downgrade() -> None:
    drop_event_tables("marketdata")
    op.drop_table("symbol", schema="marketdata")
