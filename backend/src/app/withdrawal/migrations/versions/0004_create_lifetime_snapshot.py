"""create lifetime_snapshot (additive)

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

SCHEMA = "withdrawal"


def upgrade() -> None:
    op.create_table(
        "lifetime_snapshot",
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("target", sa.Numeric(14, 2), nullable=False),
        sa.Column("median_months", sa.SmallInteger(), nullable=False),
        sa.Column("pessimistic_months", sa.SmallInteger(), nullable=False),
        sa.Column("horizon_months", sa.SmallInteger(), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("year", name="lifetime_snapshot_pkey"),
        sa.CheckConstraint("target >= 0", name="lifetime_snapshot_target_not_negative"),
        sa.CheckConstraint(
            "0 <= pessimistic_months AND pessimistic_months <= median_months "
            "AND median_months <= horizon_months",
            name="lifetime_snapshot_months_in_order",
        ),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("lifetime_snapshot", schema=SCHEMA)
