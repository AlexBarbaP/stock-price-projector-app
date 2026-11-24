"""create the quote and market_data_settings tables

Revision ID: 0004
Revises: 0003
"""

import datetime

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "quote",
        sa.Column("symbol_id", sa.Uuid(), nullable=False),
        sa.Column("price", sa.Numeric(18, 4), nullable=False),
        sa.Column("as_of", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("symbol_id", name="quote_pkey"),
        schema="marketdata",
    )
    settings = op.create_table(
        "market_data_settings",
        sa.Column("id", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("min_quote_interval_minutes", sa.Integer(), nullable=False),
        sa.Column("job_time", sa.Time(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="market_data_settings_pkey"),
        sa.CheckConstraint("id", name="market_data_settings_single_row"),
        sa.CheckConstraint(
            "min_quote_interval_minutes BETWEEN 1 AND 1440",
            name="market_data_settings_interval_range",
        ),
        schema="marketdata",
    )
    op.bulk_insert(
        settings,
        [{"id": True, "min_quote_interval_minutes": 15, "job_time": datetime.time(18, 30)}],
    )


def downgrade() -> None:
    op.drop_table("market_data_settings", schema="marketdata")
    op.drop_table("quote", schema="marketdata")
