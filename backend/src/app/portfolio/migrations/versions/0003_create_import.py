"""create the import table (parsed rows between preview and confirm)

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

SCHEMA = "portfolio"


def upgrade() -> None:
    op.create_table(
        "import",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("format", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("rows", JSONB(), nullable=False),
        sa.Column("ignored", JSONB(), nullable=False),
        sa.Column("errors", JSONB(), nullable=False),
        schema=SCHEMA,
    )
    op.create_index("import_expires_at_idx", "import", ["expires_at"], schema=SCHEMA)


def downgrade() -> None:
    op.drop_table("import", schema=SCHEMA)
