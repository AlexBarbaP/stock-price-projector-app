"""HoldingValuation at the domain seam: hand-worked numbers, typed in, never recomputed."""

from datetime import UTC, date, datetime
from decimal import Decimal

from app.portfolio.domain.ledger import SymbolLedger
from app.portfolio.domain.valuation import HoldingValuation, LatestPrice
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL, buy, dividend, eur, sell

D = date(2026, 1, 5)
MORNING = datetime(2026, 11, 20, 9, 0, tzinfo=UTC)
EVENING = datetime(2026, 11, 20, 16, 30, tzinfo=UTC)


def _worked_example() -> SymbolLedger:
    """Grill Decision 2: buy 10 @ 100 (fee 2), buy 10 @ 120 (fee 2), sell 5 @ 130 (fee 1)."""
    return SymbolLedger(
        SYMBOL,
        [
            buy(D, "10", "100", "2"),
            buy(date(2026, 2, 5), "10", "120", "2"),
            sell(date(2026, 3, 5), "5", "130", "1"),
        ],
    )


def _at(price: str, as_of: datetime = EVENING) -> LatestPrice:
    return LatestPrice(eur(price), as_of)


def test_the_worked_example_at_125_euro():
    view = HoldingValuation.value([_worked_example().holding()], {SYMBOL: _at("125")})

    (row,) = view.rows
    assert row.symbol_id == SYMBOL
    assert row.shares == Decimal("15.000000")
    assert row.average_cost == Decimal("110.0000")
    assert row.cost_basis == Decimal("1650.00")
    assert row.current_value == Decimal("1875.00")
    assert row.unrealized_gain == Decimal("225.00")
    assert row.unrealized_gain_pct == Decimal("13.64")
    assert row.realized_gain == Decimal("100.00")
    assert row.dividends == Decimal("0.00")
    assert row.fees_paid == Decimal("5.00")
    assert row.price == Decimal("125.0000")
    assert row.price_as_of == EVENING
    assert view.incomplete is False
    assert view.prices_as_of == EVENING


def test_two_symbols_and_an_account_fee_give_hand_computed_totals():
    """Second Symbol: buy 4 @ 50.25 (fee 1.50), dividend 2.40, price 60.
    It holds 4 shares, basis 201.00, value 240.00, unrealized 39.00 (39 / 201 = 19.40 %).
    Totals: basis 1,650 + 201 = 1,851.00; value 1,875 + 240 = 2,115.00; unrealized
    225 + 39 = 264.00 (264 / 1,851 = 14.26 %); realized 100.00; dividends 2.40;
    fees 5 + 1.50 + 3 (account fee) = 9.50. Prices as of the older of the two."""
    other = SymbolLedger(
        OTHER_SYMBOL,
        [buy(D, "4", "50.25", "1.50", OTHER_SYMBOL), dividend(D, "2.40", OTHER_SYMBOL)],
    )

    view = HoldingValuation.value(
        [_worked_example().holding(), other.holding()],
        {SYMBOL: _at("125", EVENING), OTHER_SYMBOL: _at("60", MORNING)},
        account_fees=eur("3"),
    )

    second = view.rows[1]
    assert second.current_value == Decimal("240.00")
    assert second.unrealized_gain == Decimal("39.00")
    assert second.unrealized_gain_pct == Decimal("19.40")
    assert second.dividends == Decimal("2.40")
    assert second.fees_paid == Decimal("1.50")
    totals = view.totals
    assert totals.cost_basis == Decimal("1851.00")
    assert totals.current_value == Decimal("2115.00")
    assert totals.unrealized_gain == Decimal("264.00")
    assert totals.unrealized_gain_pct == Decimal("14.26")
    assert totals.realized_gain == Decimal("100.00")
    assert totals.dividends == Decimal("2.40")
    assert totals.fees_paid == Decimal("9.50")
    assert view.prices_as_of == MORNING
    assert view.incomplete is False


def test_a_held_symbol_without_a_price_has_no_value_and_marks_the_totals_incomplete():
    """The second Symbol (4 @ 50.25, still backfilling) has no price. Its basis counts in the
    total basis (1,851.00); value and unrealized gain cover the priced Symbol only, and the
    total percentage is over that Symbol's basis: 225 / 1,650 = 13.64 %."""
    other = SymbolLedger(OTHER_SYMBOL, [buy(D, "4", "50.25", "1.50", OTHER_SYMBOL)])

    view = HoldingValuation.value(
        [_worked_example().holding(), other.holding()], {SYMBOL: _at("125", EVENING)}
    )

    unpriced = view.rows[1]
    assert unpriced.cost_basis == Decimal("201.00")
    assert unpriced.current_value is None
    assert unpriced.unrealized_gain is None
    assert unpriced.unrealized_gain_pct is None
    assert unpriced.price is None
    assert unpriced.price_as_of is None
    assert view.incomplete is True
    assert view.prices_as_of == EVENING
    assert view.totals.cost_basis == Decimal("1851.00")
    assert view.totals.current_value == Decimal("1875.00")
    assert view.totals.unrealized_gain == Decimal("225.00")
    assert view.totals.unrealized_gain_pct == Decimal("13.64")


def _closed() -> SymbolLedger:
    """Buy 10 @ 100 (fee 2), sell 10 @ 130 (fee 1): realized 10 x 30 = 300.00, fees 3.00."""
    return SymbolLedger(SYMBOL, [buy(D, "10", "100", "2"), sell(D, "10", "130", "1")])


def test_a_closed_position_shows_its_realized_gain_and_zero_value_even_without_a_price():
    view = HoldingValuation.value([_closed().holding()], {})

    (row,) = view.rows
    assert row.shares == Decimal("0.000000")
    assert row.cost_basis == Decimal("0.00")
    assert row.realized_gain == Decimal("300.00")
    assert row.fees_paid == Decimal("3.00")
    assert row.current_value == Decimal("0.00")
    assert row.unrealized_gain == Decimal("0.00")
    assert view.incomplete is False
    assert view.prices_as_of is None
    assert view.totals.realized_gain == Decimal("300.00")
    assert view.totals.current_value == Decimal("0.00")


def test_the_unrealized_percentage_with_a_zero_cost_basis_is_empty():
    view = HoldingValuation.value([_closed().holding()], {SYMBOL: _at("125")})

    assert view.rows[0].unrealized_gain_pct is None
    assert view.totals.unrealized_gain_pct is None


def test_totals_round_once_from_the_unrounded_figures():
    """One share of each Symbol at €0.0050 is worth €0.005: each row shows 0.00 (half-even),
    but the total is 0.005 + 0.005 = 0.01, not 0.00 + 0.00."""
    a = SymbolLedger(SYMBOL, [buy(D, "1", "0.001")])
    b = SymbolLedger(OTHER_SYMBOL, [buy(D, "1", "0.001", symbol=OTHER_SYMBOL)])

    view = HoldingValuation.value(
        [a.holding(), b.holding()], {SYMBOL: _at("0.005"), OTHER_SYMBOL: _at("0.005")}
    )

    assert [r.current_value for r in view.rows] == [Decimal("0.00"), Decimal("0.00")]
    assert view.totals.current_value == Decimal("0.01")


def test_a_closed_position_price_does_not_count_towards_prices_as_of():
    """Only held Symbols date the totals: the closed one's older price is ignored."""
    held = SymbolLedger(OTHER_SYMBOL, [buy(D, "1", "10", symbol=OTHER_SYMBOL)])

    view = HoldingValuation.value(
        [_closed().holding(), held.holding()],
        {SYMBOL: _at("125", MORNING), OTHER_SYMBOL: _at("11", EVENING)},
    )

    assert view.prices_as_of == EVENING
