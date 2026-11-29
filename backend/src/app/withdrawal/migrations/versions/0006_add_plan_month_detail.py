"""add the plan detail of spec 14: prices as of, month detail, sale labels, Not needed ETFs
(additive: every new column is nullable, so snapshots stored before read them as null)

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

SCHEMA = "withdrawal"
_MONEY = sa.Numeric(14, 2)

_MONTH_COLUMNS = (
    ("withdrawn_dividends", _MONEY),
    ("portfolio_label", sa.String(20)),
    ("multiplier", sa.Numeric(4, 2)),
    ("base_amount", _MONEY),
    ("still_to_withdraw_at_start", _MONEY),
    ("carried_in", _MONEY),
    ("opening_amount", _MONEY),
)
_LABEL_COLUMNS = (("label", sa.String(20)), ("score", sa.SmallInteger()))


def upgrade() -> None:
    op.add_column(
        "plan_snapshot",
        sa.Column("prices_as_of", sa.DateTime(timezone=True), nullable=True),
        schema=SCHEMA,
    )
    for name, type_ in _MONTH_COLUMNS:
        op.add_column("plan_month", sa.Column(name, type_, nullable=True), schema=SCHEMA)
    for table in ("plan_sale", "plan_skip"):
        for name, type_ in _LABEL_COLUMNS:
            op.add_column(table, sa.Column(name, type_, nullable=True), schema=SCHEMA)
    op.add_column(
        "plan_sale", sa.Column("previous_shares", sa.Numeric(18, 6), nullable=True), schema=SCHEMA
    )
    op.create_table(
        "plan_not_needed",
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("month", sa.SmallInteger(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("symbol_id", sa.Uuid(), nullable=False),
        sa.Column("label", sa.String(20), nullable=False),
        sa.Column("score", sa.SmallInteger(), nullable=False),
        sa.PrimaryKeyConstraint("snapshot_id", "month", "position", name="plan_not_needed_pkey"),
        sa.ForeignKeyConstraint(
            ["snapshot_id", "month"],
            [f"{SCHEMA}.plan_month.snapshot_id", f"{SCHEMA}.plan_month.month"],
            ondelete="CASCADE",
            name="plan_not_needed_month_fkey",
        ),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("plan_not_needed", schema=SCHEMA)
    op.drop_column("plan_sale", "previous_shares", schema=SCHEMA)
    for table in ("plan_skip", "plan_sale"):
        for name, _ in _LABEL_COLUMNS:
            op.drop_column(table, name, schema=SCHEMA)
    for name, _ in _MONTH_COLUMNS:
        op.drop_column("plan_month", name, schema=SCHEMA)
    op.drop_column("plan_snapshot", "prices_as_of", schema=SCHEMA)
