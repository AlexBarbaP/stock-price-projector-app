"""create ledger and transaction tables and the portfolio event tables

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

from app.platform.events.migration import create_event_tables, drop_event_tables

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

SCHEMA = "portfolio"


def upgrade() -> None:
    op.create_table(
        "ledger",
        sa.Column("ledger_key", sa.Uuid(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        schema=SCHEMA,
    )
    op.create_table(
        "transaction",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("ledger_key", sa.Uuid(), nullable=False),
        sa.Column("recorded_seq", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column("trade_date", sa.Date(), nullable=False),
        sa.Column("symbol_id", sa.Uuid(), nullable=True),
        sa.Column("quantity", sa.Numeric(30, 6), nullable=True),
        sa.Column("price", sa.Numeric(30, 4), nullable=True),
        sa.Column("amount", sa.Numeric(30, 2), nullable=False),
        sa.Column("fees", sa.Numeric(30, 2), nullable=False),
        sa.Column("source", sa.Text(), nullable=False),
        sa.Column("external_reference", sa.Text(), nullable=True),
        sa.UniqueConstraint("recorded_seq", name="transaction_recorded_seq_key"),
        sa.CheckConstraint(
            "type IN ('buy', 'sell', 'fee', 'dividend')", name="transaction_type_known"
        ),
        sa.CheckConstraint(
            "source IN ('degiro_import', 'ibkr_import', 'manual')", name="transaction_source_known"
        ),
        schema=SCHEMA,
    )
    op.create_index(
        "transaction_symbol_id_trade_date_idx",
        "transaction",
        ["symbol_id", "trade_date"],
        schema=SCHEMA,
    )
    op.create_index("transaction_trade_date_idx", "transaction", ["trade_date"], schema=SCHEMA)
    op.create_index("transaction_ledger_key_idx", "transaction", ["ledger_key"], schema=SCHEMA)
    op.create_index(
        "transaction_source_external_reference_key",
        "transaction",
        ["source", "external_reference"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("external_reference IS NOT NULL"),
    )
    create_event_tables(SCHEMA)


def downgrade() -> None:
    drop_event_tables(SCHEMA)
    op.drop_table("transaction", schema=SCHEMA)
    op.drop_table("ledger", schema=SCHEMA)
