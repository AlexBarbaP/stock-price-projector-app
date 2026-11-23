"""create identity.account (at most one row)

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "account",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("identifier", sa.Text(), nullable=False),
        sa.Column("normalised_identifier", sa.Text(), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("singleton", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("singleton", name="account_singleton_true"),
        sa.UniqueConstraint("singleton", name="account_singleton_key"),
        schema="identity",
    )
    op.create_index(
        "account_normalised_identifier_key",
        "account",
        ["normalised_identifier"],
        unique=True,
        schema="identity",
    )


def downgrade() -> None:
    op.drop_index("account_normalised_identifier_key", table_name="account", schema="identity")
    op.drop_table("account", schema="identity")
