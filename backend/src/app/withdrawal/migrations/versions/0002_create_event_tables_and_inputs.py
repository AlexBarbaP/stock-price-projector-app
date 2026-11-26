"""create withdrawal event tables, withdrawal_year and withdrawal_settings (seeded)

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

SCHEMA = "withdrawal"


def upgrade() -> None:
    create_event_tables(SCHEMA)
    op.create_table(
        "withdrawal_year",
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("target", sa.Numeric(14, 2), nullable=False),
        sa.Column("dividends_count", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("year", name="withdrawal_year_pkey"),
        sa.CheckConstraint("target >= 0", name="withdrawal_year_target_not_negative"),
        schema=SCHEMA,
    )
    settings = op.create_table(
        "withdrawal_settings",
        sa.Column("id", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("overpriced", sa.Numeric(4, 2), nullable=False),
        sa.Column("on_price", sa.Numeric(4, 2), nullable=False),
        sa.Column("underpriced", sa.Numeric(4, 2), nullable=False),
        sa.PrimaryKeyConstraint("id", name="withdrawal_settings_pkey"),
        sa.CheckConstraint("id", name="withdrawal_settings_single_row"),
        schema=SCHEMA,
    )
    op.bulk_insert(
        settings, [{"id": True, "overpriced": "1.50", "on_price": "0.75", "underpriced": "0.00"}]
    )


def downgrade() -> None:
    op.drop_table("withdrawal_settings", schema=SCHEMA)
    op.drop_table("withdrawal_year", schema=SCHEMA)
    drop_event_tables(SCHEMA)
