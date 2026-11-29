"""Hypothesis properties of the pure performance series (spec 06, seam b)."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.portfolio.domain.performance import DailyClose, DatedTransaction, performance_series
from app.portfolio.domain.transaction import TransactionType
from app.shared_kernel import SymbolId
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL

START = date(2024, 1, 1)
SYMBOLS = (SYMBOL, OTHER_SYMBOL)

quantities = st.decimals(min_value=Decimal("0.000001"), max_value=Decimal(1000), places=6)
prices = st.decimals(min_value=Decimal("0.0001"), max_value=Decimal(10000), places=4)
fees = st.decimals(min_value=Decimal(0), max_value=Decimal(20), places=2)
cash = st.decimals(min_value=Decimal("0.01"), max_value=Decimal(500), places=2)


def _trade(
    kind: TransactionType,
    day: date,
    symbol: SymbolId,
    quantity: Decimal,
    price: Decimal,
    fee: Decimal,
) -> DatedTransaction:
    return DatedTransaction(day, kind, symbol, quantity, quantity * price, fee)


def _cash(
    kind: TransactionType, day: date, symbol: SymbolId | None, amount: Decimal
) -> DatedTransaction:
    return DatedTransaction(day, kind, symbol, None, amount, Decimal(0))


@st.composite
def histories(draw: st.DrawFn) -> list[DatedTransaction]:
    """Transactions on two Symbols whose sells never exceed the shares held, in shuffled order."""
    day, held, out = START, {s: Decimal(0) for s in SYMBOLS}, list[DatedTransaction]()
    for _ in range(draw(st.integers(min_value=1, max_value=20))):
        day += timedelta(days=draw(st.integers(min_value=0, max_value=15)))
        symbol = draw(st.sampled_from(SYMBOLS))
        kinds = ["buy", "dividend", "fee", "account_fee"] + (["sell"] * 3 if held[symbol] else [])
        kind = draw(st.sampled_from(kinds))
        if kind == "buy":
            quantity = draw(quantities)
            held[symbol] += quantity
            out.append(_trade(TransactionType.BUY, day, symbol, quantity, draw(prices), draw(fees)))
        elif kind == "sell":
            quantity = draw(
                st.just(held[symbol])
                | st.decimals(min_value=Decimal("0.000001"), max_value=held[symbol], places=6)
            )
            held[symbol] -= quantity
            out.append(
                _trade(TransactionType.SELL, day, symbol, quantity, draw(prices), draw(fees))
            )
        elif kind == "dividend":
            out.append(_cash(TransactionType.DIVIDEND, day, symbol, draw(cash)))
        else:
            on = symbol if kind == "fee" else None
            out.append(_cash(TransactionType.FEE, day, on, draw(cash)))
    return draw(st.permutations(out))


@st.composite
def close_series(draw: st.DrawFn) -> dict[SymbolId, list[DailyClose]]:
    """Closes on a random subset of days, per Symbol (gaps are holidays or missing data)."""
    return {
        s: [
            DailyClose(START + timedelta(days=d), draw(prices))
            for d in sorted(draw(st.sets(st.integers(min_value=0, max_value=320), max_size=40)))
        ]
        for s in SYMBOLS
    }


def _last_day(transactions: list[DatedTransaction], extra: int) -> date:
    return max(t.trade_date for t in transactions) + timedelta(days=extra)


@given(histories(), close_series(), st.integers(min_value=0, max_value=10))
def test_last_day_net_invested_is_buys_with_fees_less_proceeds_after_fees(
    transactions: list[DatedTransaction], closes: dict[SymbolId, list[DailyClose]], extra: int
):
    today = _last_day(transactions, extra)
    buys = sum(
        (t.gross_amount + t.fees for t in transactions if t.type is TransactionType.BUY),
        Decimal(0),
    )
    proceeds = sum(
        (t.gross_amount - t.fees for t in transactions if t.type is TransactionType.SELL),
        Decimal(0),
    )

    series = performance_series(transactions, closes, {}, today)

    assert series.points[-1].day == today
    assert series.points[-1].net_invested.amount == buys - proceeds


@given(histories(), close_series(), st.integers(min_value=0, max_value=10))
def test_value_is_zero_on_days_with_no_shares_held(
    transactions: list[DatedTransaction], closes: dict[SymbolId, list[DailyClose]], extra: int
):
    today = _last_day(transactions, extra)
    change: dict[SymbolId, dict[date, Decimal]] = {s: defaultdict(Decimal) for s in SYMBOLS}
    for t in transactions:
        if t.symbol_id is not None and t.quantity is not None:
            sign = 1 if t.type is TransactionType.BUY else -1
            change[t.symbol_id][t.trade_date] += sign * t.quantity

    latest = {SYMBOL: DailyClose(today, Decimal(7))}
    series = performance_series(transactions, closes, latest, today)

    held = {s: Decimal(0) for s in SYMBOLS}
    for point in series.points:
        for s in SYMBOLS:
            held[s] += change[s][point.day]
        if all(h == 0 for h in held.values()):
            assert point.value.amount == 0


def test_a_buy_or_sell_without_a_quantity_is_refused():
    for kind in (TransactionType.BUY, TransactionType.SELL):
        with pytest.raises(ValueError, match="quantity"):
            DatedTransaction(START, kind, SYMBOL, None, Decimal(100), Decimal(0))
