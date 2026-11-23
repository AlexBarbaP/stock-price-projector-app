"""create identity.session (keyed by the token's SHA-256 hash)

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "session",
        sa.Column("token_hash", sa.Text(), primary_key=True),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        schema="identity",
    )
    op.create_index("session_last_seen_at_idx", "session", ["last_seen_at"], schema="identity")


def downgrade() -> None:
    op.drop_index("session_last_seen_at_idx", table_name="session", schema="identity")
    op.drop_table("session", schema="identity")
