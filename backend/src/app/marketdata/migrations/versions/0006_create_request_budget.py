"""create the request_budget table (additive)

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "request_budget",
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("calls_used", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("day", name="request_budget_pkey"),
        sa.CheckConstraint("calls_used >= 0", name="request_budget_calls_used_not_negative"),
        schema="marketdata",
    )


def downgrade() -> None:
    op.drop_table("request_budget", schema="marketdata")
