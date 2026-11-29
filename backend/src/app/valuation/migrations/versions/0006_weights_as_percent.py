"""convert the stored consensus weights from relative weights to percentages totalling 100

A data update on the one `valuation_settings` row (spec 14, task 23): each weight / sum x 100,
rounded to 2 dp half-even, the rounding remainder added to the largest weight (the first in model
order on a tie) so the set totals exactly 100.00. Nothing is dropped; the version stays.

Revision ID: 0006
Revises: 0005
"""

import json
from collections.abc import Mapping
from decimal import ROUND_HALF_EVEN, Decimal

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

MODELS = ("trend_channel", "monte_carlo", "record_high", "technical")
PLACES = Decimal("0.01")
TOTAL = Decimal(100)


def to_percentages(weights: Mapping[str, Decimal | float | int | str]) -> dict[str, Decimal]:
    """The weights as percentages (2 dp) that total exactly 100.00."""
    given = {m: Decimal(str(weights[m])) for m in MODELS}
    total = sum(given.values(), Decimal(0))
    if total <= 0:  # cannot happen for a stored document (one non-Monte-Carlo weight > 0)
        return {m: (TOTAL / len(MODELS)).quantize(PLACES) for m in MODELS}
    percent = {
        m: (w / total * TOTAL).quantize(PLACES, rounding=ROUND_HALF_EVEN) for m, w in given.items()
    }
    largest = max(MODELS, key=lambda m: (given[m], -MODELS.index(m)))
    percent[largest] += TOTAL - sum(percent.values(), Decimal(0))
    return percent


def convert_stored_weights(connection: sa.Connection) -> None:
    row = connection.execute(
        sa.text("SELECT document FROM valuation.valuation_settings WHERE id")
    ).first()
    if row is None:  # never saved: the defaults apply
        return
    document = dict(row.document)
    document["weights"] = {m: str(p) for m, p in to_percentages(document["weights"]).items()}
    connection.execute(
        sa.text("UPDATE valuation.valuation_settings SET document = CAST(:doc AS jsonb) WHERE id"),
        {"doc": json.dumps(document)},
    )


def upgrade() -> None:
    convert_stored_weights(op.get_bind())


def downgrade() -> None:
    """Percentages are valid relative weights, so there is nothing to undo."""
