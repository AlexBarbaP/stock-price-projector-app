"""create the product mapping table (remembered Product -> Symbol choices)

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

SCHEMA = "portfolio"


def upgrade() -> None:
    op.create_table(
        "product_mapping",
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("isin", sa.Text(), nullable=False),
        sa.Column("exchange_code", sa.Text(), nullable=False),
        sa.Column("symbol_id", sa.Uuid(), nullable=False),
        sa.PrimaryKeyConstraint("source", "isin", "exchange_code"),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("product_mapping", schema=SCHEMA)
