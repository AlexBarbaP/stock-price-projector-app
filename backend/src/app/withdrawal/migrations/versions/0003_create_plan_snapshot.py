"""create plan_snapshot, plan_month, plan_sale and plan_skip (additive)

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

SCHEMA = "withdrawal"
_MONEY = sa.Numeric(14, 2)


def _month_columns() -> list[sa.Column[object]]:
    return [
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("month", sa.SmallInteger(), nullable=False),
        sa.Column("position", sa.SmallInteger(), nullable=False),
        sa.Column("symbol_id", sa.Uuid(), nullable=False),
    ]


def _month_key(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["snapshot_id", "month"],
        [f"{SCHEMA}.plan_month.snapshot_id", f"{SCHEMA}.plan_month.month"],
        ondelete="CASCADE",
        name=f"{table}_month_fkey",
    )


def upgrade() -> None:
    op.create_table(
        "plan_snapshot",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("trigger", sa.String(40), nullable=False),
        sa.Column("inputs_fingerprint", sa.String(64), nullable=False),
        sa.Column("plan_date", sa.Date(), nullable=False),
        sa.Column("target", _MONEY, nullable=False),
        sa.Column("portfolio_score", sa.SmallInteger(), nullable=True),
        sa.Column("portfolio_label", sa.String(20), nullable=True),
        sa.Column("multiplier", sa.Numeric(4, 2), nullable=True),
        sa.Column("withdrawn_so_far", _MONEY, nullable=False),
        sa.Column("projected_year_end", _MONEY, nullable=False),
        sa.Column("shortfall", _MONEY, nullable=False),
        sa.PrimaryKeyConstraint("id", name="plan_snapshot_pkey"),
        schema=SCHEMA,
    )
    op.create_index(
        "plan_snapshot_year_created_at",
        "plan_snapshot",
        ["year", sa.text("created_at DESC"), sa.text("id DESC")],
        schema=SCHEMA,
    )
    op.create_table(
        "plan_month",
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("month", sa.SmallInteger(), nullable=False),
        sa.Column("kind", sa.String(10), nullable=False),
        sa.Column("withdrawn", _MONEY, nullable=False),
        sa.Column("amount", _MONEY, nullable=True),
        sa.Column("still_to_sell", _MONEY, nullable=True),
        sa.Column("nothing_to_sell", sa.String(30), nullable=True),
        sa.PrimaryKeyConstraint("snapshot_id", "month", name="plan_month_pkey"),
        sa.ForeignKeyConstraint(
            ["snapshot_id"],
            [f"{SCHEMA}.plan_snapshot.id"],
            ondelete="CASCADE",
            name="plan_month_snapshot_fkey",
        ),
        schema=SCHEMA,
    )
    op.create_table(
        "plan_sale",
        *_month_columns(),
        sa.Column("shares", sa.Numeric(18, 6), nullable=False),
        sa.Column("limit_price", _MONEY, nullable=False),
        sa.PrimaryKeyConstraint("snapshot_id", "month", "position", name="plan_sale_pkey"),
        _month_key("plan_sale"),
        schema=SCHEMA,
    )
    op.create_table(
        "plan_skip",
        *_month_columns(),
        sa.Column("reason", sa.String(20), nullable=False),
        sa.PrimaryKeyConstraint("snapshot_id", "month", "position", name="plan_skip_pkey"),
        _month_key("plan_skip"),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_table("plan_skip", schema=SCHEMA)
    op.drop_table("plan_sale", schema=SCHEMA)
    op.drop_table("plan_month", schema=SCHEMA)
    op.drop_index("plan_snapshot_year_created_at", "plan_snapshot", schema=SCHEMA)
    op.drop_table("plan_snapshot", schema=SCHEMA)
