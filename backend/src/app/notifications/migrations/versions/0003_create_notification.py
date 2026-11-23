"""create notifications.notification

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

SCHEMA = "notifications"


def upgrade() -> None:
    op.create_table(
        "notification",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("link_screen", sa.Text(), nullable=True),
        sa.Column("link_id", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_event_id", sa.Uuid(), nullable=True),
        sa.Column("fingerprint", sa.Text(), nullable=True),
        sa.Column("occurrences", sa.Integer(), nullable=False, server_default="1"),
        sa.CheckConstraint("occurrences >= 1", name="notification_occurrences_positive"),
        sa.CheckConstraint(
            "link_id IS NULL OR link_screen IS NOT NULL", name="notification_link_id_needs_screen"
        ),
        schema=SCHEMA,
    )
    op.create_index(
        "notification_created_at_id_idx", "notification", ["created_at", "id"], schema=SCHEMA
    )
    op.create_index(
        "notification_unread_idx",
        "notification",
        ["created_at", "id"],
        schema=SCHEMA,
        postgresql_where=sa.text("read_at IS NULL"),
    )
    op.create_index(
        "notification_source_event_id_key",
        "notification",
        ["source_event_id"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("source_event_id IS NOT NULL"),
    )
    op.create_index(
        "notification_fingerprint_created_at_idx",
        "notification",
        ["fingerprint", "created_at"],
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("notification", schema=SCHEMA)
