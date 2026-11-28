"""create quoted_fill_attempt: the newest day a Quoted-close re-fetch covered per Symbol

Additive only. A day without a Quoted close up to that day is one the provider cannot give, so
the start-up re-fetch does not ask for it again (ADR 0055).

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "quoted_fill_attempt",
        sa.Column("symbol_id", sa.Uuid(), primary_key=True),
        sa.Column("through_day", sa.Date(), nullable=False),
        schema="marketdata",
    )


def downgrade() -> None:
    op.drop_table("quoted_fill_attempt", schema="marketdata")
