"""add the nullable recorded_at to transaction (when it was recorded; spec 14)

Additive: existing rows keep NULL, as their recording time was never kept.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

SCHEMA = "portfolio"


def upgrade() -> None:
    op.add_column(
        "transaction",
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=True),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_column("transaction", "recorded_at", schema=SCHEMA)
