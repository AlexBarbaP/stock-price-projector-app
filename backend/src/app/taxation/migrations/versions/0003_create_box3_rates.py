"""create box3_rates (one row per year; nothing seeded)

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

SCHEMA = "taxation"


def upgrade() -> None:
    op.create_table(
        "box3_rates",
        sa.Column("year", sa.Integer(), primary_key=True),
        sa.Column("deemed_return", sa.Numeric(10, 6), nullable=False),
        sa.Column("allowance_per_person", sa.Numeric(14, 2), nullable=False),
        sa.Column("rate", sa.Numeric(10, 6), nullable=False),
        sa.Column("fiscal_partner", sa.Boolean(), nullable=False),
        sa.Column("owners_allocation", sa.Numeric(10, 6), nullable=False),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("box3_rates", schema=SCHEMA)
