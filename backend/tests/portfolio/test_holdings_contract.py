"""held_count is an additive, defaulted field (spec 14 contract: backend fields are additive)."""

from decimal import Decimal

from app.portfolio.adapters.inbound.holdings_http import HoldingsResponse
from app.portfolio.application.queries.views import HoldingsTotals, HoldingsView


def test_a_holdings_view_built_without_a_held_count_counts_none():
    zero = Decimal(0)
    totals = HoldingsTotals(zero, zero, zero, None, zero, zero, zero)

    assert HoldingsView([], totals, None, None, False).held_count == 0


def test_the_response_does_not_require_held_count():
    required = HoldingsResponse.model_json_schema()["required"]

    assert "held_count" not in required
