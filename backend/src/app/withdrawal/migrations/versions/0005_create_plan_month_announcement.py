"""create plan_month_announcement, the last announced Plan month (additive)

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

SCHEMA = "withdrawal"


def upgrade() -> None:
    op.create_table(
        "plan_month_announcement",
        sa.Column("id", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("plan_month", sa.String(7), nullable=False),
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("announced_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="plan_month_announcement_pkey"),
        sa.CheckConstraint("id", name="plan_month_announcement_single_row"),
        sa.CheckConstraint(
            "plan_month ~ '^[0-9]{4}-(0[1-9]|1[0-2])$'", name="plan_month_announcement_format"
        ),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("plan_month_announcement", schema=SCHEMA)
