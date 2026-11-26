"""create valuation.projection_cache (cached model results, additive)

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

SCHEMA = "valuation"


def upgrade() -> None:
    op.create_table(
        "projection_cache",
        sa.Column("symbol_id", sa.Uuid(), nullable=False),
        sa.Column("model", sa.String(), nullable=False),
        sa.Column("analysis_period", sa.String(), nullable=False),
        sa.Column("sell_window", sa.String(), nullable=False),
        sa.Column("parameters_hash", sa.String(64), nullable=False),
        sa.Column("last_price_date", sa.Date(), nullable=False),
        sa.Column("result_version", sa.Integer(), nullable=False),
        sa.Column("payload", JSONB(), nullable=False),
        sa.PrimaryKeyConstraint(
            "symbol_id",
            "model",
            "analysis_period",
            "sell_window",
            "parameters_hash",
            "last_price_date",
            "result_version",
            name="projection_cache_pkey",
        ),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("projection_cache", schema=SCHEMA)
