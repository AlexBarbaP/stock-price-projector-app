"""create valuation event tables (outbox, outbox_delivery, inbox) and valuation_settings

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

from app.platform.events.migration import create_event_tables, drop_event_tables

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

SCHEMA = "valuation"


def upgrade() -> None:
    create_event_tables(SCHEMA)
    op.create_table(
        "valuation_settings",
        sa.Column("id", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("settings_version", sa.Integer(), nullable=False),
        sa.Column("document", JSONB(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="valuation_settings_pkey"),
        sa.CheckConstraint("id", name="valuation_settings_single_row"),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("valuation_settings", schema=SCHEMA)
    drop_event_tables(SCHEMA)
