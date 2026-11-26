"""add notifications.notification.dedup_key with a unique index (additive)

A rerun trading day or a settings rerun publishes a new event ID for the same fact; the dedup key
(for example `label:<symbol>:<price date>`) keeps it to one notification (spec 12).

Revision ID: 0004
Revises: 0003
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

SCHEMA = "notifications"


def upgrade() -> None:
    op.add_column("notification", sa.Column("dedup_key", sa.Text(), nullable=True), schema=SCHEMA)
    op.create_index(
        "notification_dedup_key_key",
        "notification",
        ["dedup_key"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("dedup_key IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("notification_dedup_key_key", "notification", schema=SCHEMA)
    op.drop_column("notification", "dedup_key", schema=SCHEMA)
