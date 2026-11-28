"""Hypothesis properties of `SymbolLedger` (spec 04, Grill Decisions 1, 2, 7 and 14)."""

from contextlib import suppress
from datetime import date, timedelta
from decimal import Decimal

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from app.portfolio.domain.errors import NegativeHoldingError
from app.portfolio.domain.ledger import SymbolLedger
from app.portfolio.domain.transaction import Transaction, TransactionType
from tests.portfolio.builders import SYMBOL, buy, dividend, fee, sell

START = date(2020, 1, 1)
TOLERANCE = Decimal("1e-12")

quantities = st.decimals(min_value=Decimal("0.000001"), max_value=Decimal(1000), places=6)
prices = st.decimals(min_value=Decimal("0.0001"), max_value=Decimal(10000), places=4)
fees = st.decimals(min_value=Decimal(0), max_value=Decimal(20), places=2)
cash = st.decimals(min_value=Decimal("0.01"), max_value=Decimal(500), places=2)


@st.composite
def valid_sequences(draw: st.DrawFn) -> list[Transaction]:
    """Transactions in date order whose sells never exceed the shares held before them."""
    day, shares, out = START, Decimal(0), list[Transaction]()
    for _ in range(draw(st.integers(min_value=1, max_value=25))):
        day += timedelta(days=draw(st.integers(min_value=0, max_value=40)))
        kinds = ["buy", "dividend", "fee"] + (["sell"] * 2 if shares > 0 else [])
        kind = draw(st.sampled_from(kinds))
        if kind == "buy":
            quantity = draw(quantities)
            shares += quantity
            out.append(buy(day, str(quantity), str(draw(prices)), str(draw(fees))))
        elif kind == "sell":
            quantity = draw(
                st.just(shares)
                | st.decimals(min_value=Decimal("0.000001"), max_value=shares, places=6)
            )
            shares -= quantity
            out.append(sell(day, str(quantity), str(draw(prices)), str(draw(fees))))
        elif kind == "dividend":
            out.append(dividend(day, str(draw(cash))))
        else:
            out.append(fee(day, str(draw(cash)), symbol=SYMBOL))
    return out


def _ledger(transactions: list[Transaction]) -> SymbolLedger:
    ledger = SymbolLedger(SYMBOL)
    for tx in transactions:
        ledger.record(tx)
    return ledger


def _gross(transactions: list[Transaction], kind: TransactionType) -> Decimal:
    total = Decimal(0)
    for tx in transactions:
        if tx.type is kind:
            assert tx.quantity is not None and tx.price is not None
            total += tx.quantity * tx.price.amount
    return total


@st.composite
def any_trades(draw: st.DrawFn) -> list[Transaction]:
    """Buys and sells on random dates in random recording order; many sells oversell."""
    out = list[Transaction]()
    for _ in range(draw(st.integers(min_value=1, max_value=20))):
        day = START + timedelta(days=draw(st.integers(min_value=0, max_value=60)))
        make = draw(st.sampled_from([buy, sell]))
        out.append(make(day, str(draw(quantities)), str(draw(prices)), str(draw(fees))))
    return out


@given(any_trades())
def test_shares_and_cost_basis_are_never_negative_at_any_date(
    attempts: list[Transaction],
) -> None:
    ledger = SymbolLedger(SYMBOL)
    for tx in attempts:
        with suppress(NegativeHoldingError):
            ledger.record(tx)
    kept = list(ledger.transactions)

    shares = Decimal(0)
    for day in sorted({tx.trade_date for tx in kept}):
        for tx in (tx for tx in kept if tx.trade_date == day):
            assert tx.quantity is not None
            shares += tx.quantity if tx.type is TransactionType.BUY else -tx.quantity
        assert shares >= 0
        so_far = SymbolLedger(SYMBOL, [tx for tx in kept if tx.trade_date <= day]).holding()
        assert so_far.shares == shares
        assert so_far.cost_basis.amount >= 0


@given(valid_sequences(), prices)
def test_realized_plus_unrealized_equals_value_plus_sells_minus_buys(
    transactions: list[Transaction], price: Decimal
) -> None:
    holding = _ledger(transactions).holding()
    value = holding.shares * price
    unrealized = value - holding.cost_basis.amount
    buys = _gross(transactions, TransactionType.BUY)
    sells = _gross(transactions, TransactionType.SELL)

    assert abs(holding.realized_gain.amount + unrealized - (value + sells - buys)) <= TOLERANCE


@given(valid_sequences(), st.data())
def test_removing_then_recording_again_restores_the_holding(
    transactions: list[Transaction], data: st.DataObject
) -> None:
    ledger = _ledger(transactions)
    before = ledger.holding()
    tx = data.draw(st.sampled_from(transactions))
    try:
        ledger.remove(tx.transaction_id)
    except NegativeHoldingError:
        assume(False)  # removing this buy would break a later sell; nothing to restore

    ledger.record(tx)

    after = ledger.holding()
    # Re-recording a sell reorders same-day sells, so the figures can differ in the last digits.
    assert after.shares == before.shares
    assert after.dividends == before.dividends
    assert after.fees_paid == before.fees_paid
    for name in ("average_cost", "cost_basis", "realized_gain"):
        assert abs(getattr(after, name).amount - getattr(before, name).amount) <= TOLERANCE


@given(valid_sequences(), st.data())
def test_a_sell_beyond_the_holding_raises(
    transactions: list[Transaction], data: st.DataObject
) -> None:
    ledger = _ledger(transactions)
    held = ledger.holding().shares
    requested = held + data.draw(quantities)
    later = max(tx.trade_date for tx in transactions) + timedelta(days=1)

    with pytest.raises(NegativeHoldingError) as raised:
        ledger.record(sell(later, str(requested), "1"))

    assert (raised.value.held, raised.value.requested) == (held, requested)
    assert ledger.holding().shares == held
