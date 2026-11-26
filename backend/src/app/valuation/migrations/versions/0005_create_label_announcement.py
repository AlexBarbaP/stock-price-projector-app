"""create valuation.label_announcement (the label last told to the owner per Symbol, additive)

Its own table, so dropping a Symbol's label board entry on a day without a score keeps it.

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
    op.create_table(
        "label_announcement",
        sa.Column("symbol_id", sa.Uuid(), nullable=False),
        sa.Column("announced_label", sa.String(), nullable=False),
        sa.Column("last_price_date", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("symbol_id", name="label_announcement_pkey"),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("label_announcement", schema=SCHEMA)
