"""Hand-worked ledger examples (spec 04, Grill Decisions 1, 2 and 7).

Every expected number is typed in by hand; nothing is recomputed the way the code computes it.
"""

from datetime import date
from decimal import Decimal

from app.portfolio.domain.ledger import AccountLedger, SymbolLedger
from tests.portfolio.builders import SYMBOL, buy, dividend, eur, fee, sell


def test_grill_decision_2_worked_example() -> None:
    ledger = SymbolLedger(SYMBOL)
    ledger.record(buy(date(2025, 1, 6), "10", "100", fees="2"))
    ledger.record(buy(date(2025, 2, 3), "10", "120", fees="2"))
    ledger.record(sell(date(2025, 3, 3), "5", "130", fees="1"))

    holding = ledger.holding()

    assert holding.symbol_id == SYMBOL
    assert holding.shares == Decimal("15")
    assert holding.average_cost == eur("110.0000")
    assert holding.cost_basis == eur("1650.00")
    assert holding.realized_gain == eur("100.00")
    assert holding.dividends == eur("0")
    assert holding.fees_paid == eur("5.00")


def test_full_sell_to_zero_then_a_fresh_buy_starts_a_new_average() -> None:
    # Buy 1 @ 10 and 2 @ 20: basis 50 over 3 shares, an average (16.666...) that does not divide
    # exactly. Sell all 3 @ 12: proceeds 36, realized 36 - 50 = -14, exactly.
    # Closed position: 0 shares, basis 0, average 0. Then buy 4 @ 30: average 30, basis 120.
    ledger = SymbolLedger(SYMBOL)
    ledger.record(buy(date(2025, 1, 6), "1", "10", fees="1"))
    ledger.record(buy(date(2025, 1, 7), "2", "20", fees="1"))
    ledger.record(sell(date(2025, 1, 8), "3", "12", fees="1"))

    closed = ledger.holding()
    assert closed.shares == Decimal("0")
    assert closed.average_cost == eur("0")
    assert closed.cost_basis == eur("0")
    assert closed.realized_gain == eur("-14")
    assert closed.fees_paid == eur("3")

    ledger.record(buy(date(2025, 2, 3), "4", "30", fees="1"))

    reopened = ledger.holding()
    assert reopened.shares == Decimal("4")
    assert reopened.average_cost == eur("30")
    assert reopened.cost_basis == eur("120")
    assert reopened.realized_gain == eur("-14")
    assert reopened.fees_paid == eur("4")


def test_dividend_and_symbol_less_fee_leave_the_cost_alone() -> None:
    # Buy 8 @ 25 (fee 1.50): basis 200, average 25. A €3.20 dividend and a €0.75 fee on the
    # Symbol change dividends and fees paid only. A €2.50 account fee lives in the AccountLedger.
    ledger = SymbolLedger(SYMBOL)
    account = AccountLedger()
    ledger.record(buy(date(2025, 5, 2), "8", "25", fees="1.50"))
    ledger.record(dividend(date(2025, 6, 2), "3.20"))
    ledger.record(fee(date(2025, 6, 2), "0.75", symbol=SYMBOL))
    account.record(fee(date(2025, 6, 30), "2.50"))

    holding = ledger.holding()
    assert holding.shares == Decimal("8")
    assert holding.average_cost == eur("25")
    assert holding.cost_basis == eur("200")
    assert holding.realized_gain == eur("0")
    assert holding.dividends == eur("3.20")
    assert holding.fees_paid == eur("2.25")
    assert account.fees_paid() == eur("2.50")


def test_same_date_buy_applies_before_a_sell_recorded_earlier() -> None:
    # Own 10 @ 50. On 1 April a sell of 5 @ 70 is recorded first, then a buy of 10 @ 80.
    # Order rule: the buy applies first, so 20 shares at average (500 + 800) / 20 = 65,
    # then the sell removes 5 x 65 = 325; realized 5 x (70 - 65) = 25; 15 left, basis 975.
    # (Recording order would give realized 100 and average 70 instead.)
    ledger = SymbolLedger(SYMBOL)
    ledger.record(buy(date(2025, 3, 3), "10", "50"))
    ledger.record(sell(date(2025, 4, 1), "5", "70"))
    ledger.record(buy(date(2025, 4, 1), "10", "80"))

    holding = ledger.holding()

    assert holding.shares == Decimal("15")
    assert holding.average_cost == eur("65")
    assert holding.cost_basis == eur("975")
    assert holding.realized_gain == eur("25")


def test_same_date_sell_recorded_before_its_covering_buy_is_accepted() -> None:
    # Nothing held before 1 April. The sell of 5 @ 70 is stored before a buy of 10 @ 80 (a
    # reloaded ledger; `record` would refuse the lone sell, as it is checked one command at a time).
    # Order rule: the buy applies first, so the sell is covered: 10 @ 80 then sell 5 leaves
    # 5 shares at average 80, basis 400; realized 5 x (70 - 80) = -50.
    ledger = SymbolLedger(
        SYMBOL,
        [sell(date(2025, 4, 1), "5", "70"), buy(date(2025, 4, 1), "10", "80")],
    )

    holding = ledger.holding()

    assert holding.shares == Decimal("5")
    assert holding.average_cost == eur("80")
    assert holding.cost_basis == eur("400")
    assert holding.realized_gain == eur("-50")
