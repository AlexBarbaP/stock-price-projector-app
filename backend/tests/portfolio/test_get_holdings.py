"""GetHoldings and GetHolding at the use-case seam: fake read model, prices and catalog."""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest

from app.portfolio.application.errors import HoldingNotFoundError
from app.portfolio.application.ports.outbound.latest_prices import MarketPrice
from app.portfolio.application.ports.outbound.symbol_catalog import CatalogSymbol
from app.portfolio.application.queries.holdings import GetHolding, GetHoldings
from app.portfolio.application.queries.views import TransactionFilters, TransactionRow
from app.portfolio.domain.errors import NegativeHoldingError
from app.portfolio.domain.transaction import Transaction
from app.shared_kernel import DateRange, SymbolId
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL, buy, eur, fee, sell
from tests.portfolio.fakes import FAKE_ISIN, FakeCatalog

D = date(2026, 1, 5)
AS_OF = datetime(2026, 11, 20, 16, 30, tzinfo=UTC)
AGE = timedelta(minutes=12)


def _row(tx: Transaction) -> TransactionRow:
    return TransactionRow(
        id=tx.transaction_id,
        type=tx.type,
        trade_date=tx.trade_date,
        symbol_id=tx.symbol_id,
        symbol_name=None,
        ticker=None,
        quantity=tx.quantity,
        price=None if tx.price is None else tx.price.amount,
        amount=tx.amount.amount,
        fees=tx.fees.amount,
        source=tx.source,
        external_reference=None,
    )


class FixedReader:
    """Fake `TransactionReadModel`: every ledger row in recording order."""

    def __init__(self, *transactions: Transaction) -> None:
        self._rows = [_row(tx) for tx in transactions]
        self.calls = 0

    async def list(
        self, filters: TransactionFilters, after: tuple[date, UUID] | None, limit: int
    ) -> list[TransactionRow]:
        raise NotImplementedError

    async def cash_flows(self, period: DateRange | None) -> list[TransactionRow]:
        raise NotImplementedError

    async def all_ledger_rows(self) -> list[TransactionRow]:
        self.calls += 1
        return list(self._rows)

    async def ledger_rows(self, symbol_id: SymbolId) -> list[TransactionRow]:
        self.calls += 1
        return [r for r in self._rows if r.symbol_id == symbol_id]


class FakePrices:
    """Fake `LatestPrices`: fixed prices; records each call."""

    def __init__(self, prices: Mapping[SymbolId, str]) -> None:
        self._prices = prices
        self.calls: list[list[SymbolId]] = []

    async def latest(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, MarketPrice]:
        self.calls.append(list(symbol_ids))
        return {
            s: MarketPrice(eur(self._prices[s]), AS_OF, AGE)
            for s in symbol_ids
            if s in self._prices
        }


class CountingCatalog(FakeCatalog):
    def __init__(self, *tracked: SymbolId) -> None:
        super().__init__(*tracked)
        self.calls: list[list[SymbolId]] = []

    async def summaries(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, CatalogSymbol]:
        self.calls.append(list(symbol_ids))
        return await super().summaries(symbol_ids)


def _worked_example() -> list[Transaction]:
    return [
        buy(D, "10", "100", "2"),
        buy(date(2026, 2, 5), "10", "120", "2"),
        sell(date(2026, 3, 5), "5", "130", "1"),
    ]


async def test_a_row_carries_the_valuation_the_name_isin_and_data_age():
    get = GetHoldings(
        FixedReader(*_worked_example()), FakePrices({SYMBOL: "125"}), FakeCatalog(SYMBOL)
    )

    view = await get()

    (row,) = view.rows
    assert row.symbol_id == SYMBOL
    assert row.name == "Fake World Fund"
    assert row.isin == FAKE_ISIN
    assert row.shares == Decimal("15.000000")
    assert row.current_value == Decimal("1875.00")
    assert row.unrealized_gain_pct == Decimal("13.64")
    assert row.price == Decimal("125.0000")
    assert row.price_as_of == AS_OF
    assert row.data_age == AGE
    assert view.prices_as_of == AS_OF
    assert view.incomplete is False


async def test_thirty_symbols_cost_one_price_call_and_one_catalog_call():
    symbols = [SymbolId(UUID(f"00000000-0000-7000-8000-{n:012d}")) for n in range(1, 31)]
    reader = FixedReader(*[buy(D, "1", "10", symbol=s) for s in symbols for _ in range(2)])
    prices = FakePrices(dict.fromkeys(symbols, "11"))
    catalog = CountingCatalog(*symbols)

    view = await GetHoldings(reader, prices, catalog)()

    assert len(view.rows) == 30
    assert reader.calls == 1
    assert len(prices.calls) == 1
    assert set(prices.calls[0]) == set(symbols)
    assert len(catalog.calls) == 1
    assert set(catalog.calls[0]) == set(symbols)


async def test_account_fees_count_in_the_totals_only():
    """Fees 2 + 2 + 1 = 5.00 on the Symbol, plus a €3 account fee: 8.00 in the totals."""
    reader = FixedReader(*_worked_example(), fee(D, "3"))

    view = await GetHoldings(reader, FakePrices({SYMBOL: "125"}), FakeCatalog(SYMBOL))()

    assert [r.symbol_id for r in view.rows] == [SYMBOL]
    assert view.rows[0].fees_paid == Decimal("5.00")
    assert view.totals.fees_paid == Decimal("8.00")


async def test_an_empty_wallet_asks_marketdata_nothing():
    prices = FakePrices({})
    catalog = CountingCatalog()

    view = await GetHoldings(FixedReader(), prices, catalog)()

    assert view.rows == []
    assert view.totals.current_value == Decimal("0.00")
    assert view.prices_as_of is None
    assert prices.calls == []
    assert catalog.calls == []


async def test_a_symbol_without_a_price_has_no_data_age():
    reader = FixedReader(*_worked_example(), buy(D, "1", "10", symbol=OTHER_SYMBOL))

    view = await GetHoldings(
        reader, FakePrices({SYMBOL: "125"}), FakeCatalog(SYMBOL, OTHER_SYMBOL)
    )()

    unpriced = next(r for r in view.rows if r.symbol_id == OTHER_SYMBOL)
    assert unpriced.data_age is None
    assert unpriced.price_as_of is None
    assert view.incomplete is True


async def test_get_holding_returns_one_symbols_row():
    reader = FixedReader(*_worked_example(), buy(D, "1", "10", symbol=OTHER_SYMBOL))

    row = await GetHolding(reader, FakePrices({SYMBOL: "125"}), FakeCatalog(SYMBOL))(SYMBOL)

    assert row.symbol_id == SYMBOL
    assert row.current_value == Decimal("1875.00")
    assert row.realized_gain == Decimal("100.00")


async def test_get_holding_of_a_symbol_without_transactions_is_not_found():
    reader = FixedReader(*_worked_example())

    with pytest.raises(HoldingNotFoundError):
        await GetHolding(reader, FakePrices({}), FakeCatalog(SYMBOL))(OTHER_SYMBOL)


async def test_get_holding_on_a_trade_date_counts_the_shares_held_then():
    reader = FixedReader(*_worked_example())
    get = GetHolding(reader, FakePrices({SYMBOL: "125"}), FakeCatalog(SYMBOL))

    between = await get(SYMBOL, on=date(2026, 2, 20))
    on_the_sale = await get(SYMBOL, on=date(2026, 3, 5))

    assert between.shares == Decimal("20")
    assert on_the_sale.shares == Decimal("15")


async def test_get_holding_on_a_date_before_the_first_buy_is_not_found():
    reader = FixedReader(*_worked_example())

    with pytest.raises(HoldingNotFoundError):
        await GetHolding(reader, FakePrices({}), FakeCatalog(SYMBOL))(SYMBOL, on=date(2025, 12, 31))


async def test_get_holding_leaving_out_a_transaction_counts_without_it():
    sale = sell(date(2026, 3, 5), "5", "130", "1")
    reader = FixedReader(buy(D, "10", "100", "2"), buy(date(2026, 2, 5), "10", "120", "2"), sale)

    row = await GetHolding(reader, FakePrices({SYMBOL: "125"}), FakeCatalog(SYMBOL))(
        SYMBOL, on=date(2026, 3, 10), leaving_out=sale.transaction_id
    )

    assert row.shares == Decimal("20")


async def test_get_holding_leaving_out_a_buy_a_sale_needs_floors_shares_at_zero():
    first = buy(D, "10", "100", "0")
    reader = FixedReader(first, sell(D, "5", "100", "0"))

    row = await GetHolding(reader, FakePrices({SYMBOL: "125"}), FakeCatalog(SYMBOL))(
        SYMBOL, on=D, leaving_out=first.transaction_id
    )

    assert row.shares == Decimal("0")


def _oversold() -> list[Transaction]:
    """A stored ledger the aggregate would refuse (a manual DB edit): sells 10 of 5 held."""
    return [buy(D, "5", "100", "0"), sell(date(2026, 1, 6), "10", "100", "0")]


async def test_the_unfiltered_holdings_fail_loudly_on_an_oversold_stored_ledger():
    get = GetHoldings(FixedReader(*_oversold()), FakePrices({SYMBOL: "125"}), FakeCatalog(SYMBOL))

    with pytest.raises(NegativeHoldingError):
        await get()


async def test_an_unfiltered_get_holding_fails_loudly_on_an_oversold_stored_ledger():
    get = GetHolding(FixedReader(*_oversold()), FakePrices({SYMBOL: "125"}), FakeCatalog(SYMBOL))

    with pytest.raises(NegativeHoldingError):
        await get(SYMBOL)


async def test_a_filtered_get_holding_floors_an_oversold_stored_ledger_at_zero():
    get = GetHolding(FixedReader(*_oversold()), FakePrices({SYMBOL: "125"}), FakeCatalog(SYMBOL))

    row = await get(SYMBOL, on=date(2026, 1, 6))

    assert row.shares == Decimal("0")
