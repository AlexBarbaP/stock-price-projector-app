"""create taxation event tables (outbox, outbox_delivery, inbox) and holding_movement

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

SCHEMA = "taxation"


def upgrade() -> None:
    create_event_tables(SCHEMA)
    op.create_table(
        "holding_movement",
        sa.Column("transaction_id", sa.Uuid(), primary_key=True),
        sa.Column("symbol_id", sa.Uuid(), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("shares_change", sa.Numeric(30, 6), nullable=False),
        sa.Column("last_event_id", sa.Uuid(), nullable=False),
        sa.Column("tombstone", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        schema=SCHEMA,
    )
    op.create_index(
        "holding_movement_trade_date_idx", "holding_movement", ["trade_date"], schema=SCHEMA
    )


def downgrade() -> None:
    op.drop_table("holding_movement", schema=SCHEMA)
    drop_event_tables(SCHEMA)
