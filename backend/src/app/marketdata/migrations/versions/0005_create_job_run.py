"""create the job_run table (additive)

Revision ID: 0005
Revises: 0004
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "job_run",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("job", sa.Text(), nullable=False),
        sa.Column("trading_day", sa.Date(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("symbols_updated", sa.Integer(), nullable=False),
        sa.Column("symbols_failed", sa.Integer(), nullable=False),
        sa.Column("provider_calls", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="job_run_pkey"),
        sa.UniqueConstraint("job", "trading_day", name="job_run_job_day_key"),
        sa.CheckConstraint("status IN ('succeeded', 'failed')", name="job_run_status_known"),
        schema="marketdata",
    )
    op.create_index("job_run_status_day", "job_run", ["status", "trading_day"], schema="marketdata")


def downgrade() -> None:
    op.drop_index("job_run_status_day", table_name="job_run", schema="marketdata")
    op.drop_table("job_run", schema="marketdata")
