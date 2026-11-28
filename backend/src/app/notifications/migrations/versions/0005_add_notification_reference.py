"""add notifications.notification.reference (additive, nullable)

The error reference of an unexpected error or a dead-lettered event, so the screen can show and
copy it without parsing the message.

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

SCHEMA = "notifications"


def upgrade() -> None:
    op.add_column("notification", sa.Column("reference", sa.Text(), nullable=True), schema=SCHEMA)


def downgrade() -> None:
    op.drop_column("notification", "reference", schema=SCHEMA)
