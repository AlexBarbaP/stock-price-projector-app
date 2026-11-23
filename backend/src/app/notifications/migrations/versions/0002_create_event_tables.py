"""create notifications event tables (outbox, outbox_delivery, inbox)

Revision ID: 0002
Revises: 0001
"""

from app.platform.events.migration import create_event_tables, drop_event_tables

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    create_event_tables("notifications")


def downgrade() -> None:
    drop_event_tables("notifications")
