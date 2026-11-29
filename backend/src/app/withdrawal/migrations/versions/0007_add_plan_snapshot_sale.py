"""add the Triggering sale of a sale-recorded Plan snapshot (spec 14; additive: the new columns
are nullable, so snapshots stored before read them as null)

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

SCHEMA = "withdrawal"

_COLUMNS = (
    ("sale_symbol_id", sa.Uuid()),
    ("sale_shares", sa.Numeric(18, 6)),
    ("sale_price", sa.Numeric(14, 4)),
)


def upgrade() -> None:
    for name, type_ in _COLUMNS:
        op.add_column("plan_snapshot", sa.Column(name, type_, nullable=True), schema=SCHEMA)


def downgrade() -> None:
    for name, _ in reversed(_COLUMNS):
        op.drop_column("plan_snapshot", name, schema=SCHEMA)
