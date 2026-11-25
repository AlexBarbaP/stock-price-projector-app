"""PortfolioPerformance at the use-case seam (spec 06, seam a): fake read model, close series and
Latest prices, hand-worked examples. Fake data only."""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from app.platform.clock import FixedClock
from app.portfolio.application.ports.outbound.close_prices import DailyClose
from app.portfolio.application.ports.outbound.latest_prices import MarketPrice
from app.portfolio.application.queries.performance import PortfolioPerformance
from app.portfolio.application.queries.views import (
    PerformanceView,
    TransactionFilters,
    TransactionRow,
)
from app.portfolio.domain.transaction import Transaction
from app.shared_kernel import DateRange, SymbolId
from tests.portfolio.builders import OTHER_SYMBOL, SYMBOL, buy, dividend, eur, fee, sell

MON_16 = date(2026, 11, 16)
TUE_17 = date(2026, 11, 17)
WED_18 = date(2026, 11, 18)
THU_19 = date(2026, 11, 19)
THU_NOON = datetime(2026, 11, 19, 12, 0, tzinfo=UTC)
FRI = date(2026, 11, 20)
SAT = date(2026, 11, 21)
SUN = date(2026, 11, 22)
MON = date(2026, 11, 23)
TUE = date(2026, 11, 24)
NOW = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)
AS_OF = datetime(2026, 11, 24, 10, 30, tzinfo=UTC)
AGE = NOW - AS_OF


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


class CashFlowReader:
    """Fake `TransactionReadModel`: only the cash-flow read, by trade date; counts calls."""

    def __init__(self, *transactions: Transaction) -> None:
        self._rows = sorted((_row(tx) for tx in transactions), key=lambda r: r.trade_date)
        self.periods: list[DateRange | None] = []

    async def list(
        self, filters: TransactionFilters, after: tuple[date, UUID] | None, limit: int
    ) -> list[TransactionRow]:
        raise NotImplementedError

    async def all_ledger_rows(self) -> list[TransactionRow]:
        raise NotImplementedError

    async def ledger_rows(self, symbol_id: SymbolId) -> list[TransactionRow]:
        raise NotImplementedError

    async def cash_flows(self, period: DateRange | None) -> list[TransactionRow]:
        self.periods.append(period)
        return list(self._rows)


class FakeCloses:
    """Fake `ClosePrices`: fixed closes per Symbol, cut to the period; records each call."""

    def __init__(self, closes: Mapping[SymbolId, Mapping[date, str]]) -> None:
        self._closes = closes
        self.calls: list[tuple[list[SymbolId], DateRange]] = []

    async def series(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, Sequence[DailyClose]]:
        self.calls.append((list(symbol_ids), period))
        return {
            s: [
                DailyClose(d, Decimal(c))
                for d, c in sorted(self._closes.get(s, {}).items())
                if period.contains(d)
            ]
            for s in symbol_ids
        }


class FakePrices:
    """Fake `LatestPrices`: fixed prices as of `AS_OF`; records each call."""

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


def _query(
    transactions: Sequence[Transaction],
    closes: Mapping[SymbolId, Mapping[date, str]],
    latest: Mapping[SymbolId, str],
    now: datetime = NOW,
) -> tuple[PortfolioPerformance, CashFlowReader, FakeCloses, FakePrices]:
    reader = CashFlowReader(*transactions)
    series = FakeCloses(closes)
    prices = FakePrices(latest)
    return PortfolioPerformance(reader, series, prices, FixedClock(now)), reader, series, prices


def _points(view: PerformanceView) -> list[tuple[date, str, str, str, str | None]]:
    return [
        (
            p.day,
            str(p.value),
            str(p.net_invested),
            str(p.difference),
            None if p.difference_pct is None else str(p.difference_pct),
        )
        for p in view.points
    ]


async def test_a_buy_held_over_a_weekend_carries_fridays_close_forward():
    """Buy 10 @ 100 + fee 2 on Friday: net invested 1,002. Closes Fri 101, Mon 99; today
    (Tue) the Latest price 98.50. Sat and Sun carry Friday's 1,010 forward."""
    query, *_ = _query(
        [buy(FRI, "10", "100", "2")],
        {SYMBOL: {FRI: "101", MON: "99"}},
        {SYMBOL: "98.50"},
    )

    view = await query()

    assert _points(view) == [
        (FRI, "1010.00", "1002.00", "8.00", "0.80"),
        (SAT, "1010.00", "1002.00", "8.00", "0.80"),
        (SUN, "1010.00", "1002.00", "8.00", "0.80"),
        (MON, "990.00", "1002.00", "-12.00", "-1.20"),
        (TUE, "985.00", "1002.00", "-17.00", "-1.70"),
    ]
    assert view.missing_prices == []
    assert view.latest_price_date == AS_OF.date()
    assert view.prices_as_of == AS_OF
    assert view.data_age == AGE


async def test_a_partial_sale_lowers_net_invested_by_the_proceeds_after_fees():
    """Buy 10 @ 100 + fee 2 (net invested 1,002); sell 4 @ 110 - fee 1 on Wednesday: proceeds
    439, so net invested 563 and 6 shares left."""
    query, *_ = _query(
        [buy(MON_16, "10", "100", "2"), sell(WED_18, "4", "110", "1")],
        {SYMBOL: {MON_16: "100", TUE_17: "105", WED_18: "110", THU_19: "108"}},
        {SYMBOL: "108"},
        now=THU_NOON,
    )

    view = await query()

    assert _points(view) == [
        (MON_16, "1000.00", "1002.00", "-2.00", "-0.20"),
        (TUE_17, "1050.00", "1002.00", "48.00", "4.79"),
        (WED_18, "660.00", "563.00", "97.00", "17.23"),
        (THU_19, "648.00", "563.00", "85.00", "15.10"),
    ]


async def test_two_symbols_with_different_trading_calendars_each_carry_their_own_close():
    """2 x SYMBOL @ 50 on Monday (closes Mon 50, Wed 52: no Tuesday close); 1 x OTHER @ 200 on
    Tuesday (closes Tue 200, Thu 210: no Wednesday close). Today Thursday: 53 and 210."""
    query, *_ = _query(
        [buy(MON_16, "2", "50"), buy(TUE_17, "1", "200", symbol=OTHER_SYMBOL)],
        {
            SYMBOL: {MON_16: "50", WED_18: "52"},
            OTHER_SYMBOL: {TUE_17: "200", THU_19: "210"},
        },
        {SYMBOL: "53", OTHER_SYMBOL: "210"},
        now=THU_NOON,
    )

    view = await query()

    assert _points(view) == [
        (MON_16, "100.00", "100.00", "0.00", "0.00"),
        (TUE_17, "300.00", "300.00", "0.00", "0.00"),
        (WED_18, "304.00", "300.00", "4.00", "1.33"),
        (THU_19, "316.00", "300.00", "16.00", "5.33"),
    ]
    assert view.missing_prices == []


async def test_buy_fees_count_but_an_account_fee_and_a_dividend_do_not():
    """Buy 10 @ 20 + fee 1.50: net invested 201.50, unchanged by a fee of 3 on Tuesday and a
    dividend of 5 on Wednesday. Close Monday 20; today (Wednesday) 21."""
    query, *_ = _query(
        [buy(MON_16, "10", "20", "1.50"), fee(TUE_17, "3"), dividend(WED_18, "5")],
        {SYMBOL: {MON_16: "20"}},
        {SYMBOL: "21"},
        now=datetime(2026, 11, 18, 12, 0, tzinfo=UTC),
    )

    view = await query()

    assert _points(view) == [
        (MON_16, "200.00", "201.50", "-1.50", "-0.74"),
        (TUE_17, "200.00", "201.50", "-1.50", "-0.74"),
        (WED_18, "210.00", "201.50", "8.50", "4.22"),
    ]


async def test_todays_point_uses_the_latest_price_not_todays_close():
    """Thursday has a close of 108, but the Latest price (a newer quote) is 112."""
    query, *_ = _query(
        [buy(WED_18, "10", "100")],
        {SYMBOL: {WED_18: "100", THU_19: "108"}},
        {SYMBOL: "112"},
        now=THU_NOON,
    )

    view = await query()

    assert _points(view)[-1] == (THU_19, "1120.00", "1000.00", "120.00", "12.00")


async def test_a_held_symbol_without_a_close_adds_nothing_and_is_listed_as_missing():
    """OTHER's closes start on Wednesday: Monday and Tuesday miss its value."""
    query, *_ = _query(
        [buy(MON_16, "1", "100"), buy(MON_16, "2", "10", symbol=OTHER_SYMBOL)],
        {SYMBOL: {MON_16: "100"}, OTHER_SYMBOL: {WED_18: "11"}},
        {SYMBOL: "100", OTHER_SYMBOL: "11"},
        now=datetime(2026, 11, 18, 12, 0, tzinfo=UTC),
    )

    view = await query()

    assert _points(view) == [
        (MON_16, "100.00", "120.00", "-20.00", "-16.67"),
        (TUE_17, "100.00", "120.00", "-20.00", "-16.67"),
        (WED_18, "122.00", "120.00", "2.00", "1.67"),
    ]
    assert view.missing_prices == [OTHER_SYMBOL]


async def test_an_empty_wallet_returns_an_empty_series_without_asking_for_prices():
    query, reader, closes, prices = _query([], {}, {})

    view = await query()

    assert view.points == []
    assert view.missing_prices == []
    assert view.latest_price_date is None
    assert view.prices_as_of is None
    assert view.data_age is None
    assert reader.periods == [None]
    assert closes.calls == []
    assert prices.calls == []


async def test_one_read_one_close_series_batch_and_one_latest_price_batch():
    query, reader, closes, prices = _query(
        [buy(MON_16, "1", "100"), buy(TUE_17, "1", "10", symbol=OTHER_SYMBOL), fee(MON_16, "1")],
        {},
        {},
        now=THU_NOON,
    )

    await query()

    assert reader.periods == [None]
    assert closes.calls == [([SYMBOL, OTHER_SYMBOL], DateRange(MON_16, THU_19))]
    assert prices.calls == [[SYMBOL, OTHER_SYMBOL]]


async def test_a_wallet_sold_out_has_no_latest_price_date_and_no_percentage():
    """Buy 1 @ 100, sell it @ 150: net invested -150 + 100 = -50, nothing held."""
    query, *_ = _query(
        [buy(MON_16, "1", "100"), sell(TUE_17, "1", "150")],
        {SYMBOL: {MON_16: "100", TUE_17: "150"}},
        {SYMBOL: "150"},
        now=datetime(2026, 11, 17, 18, 0, tzinfo=UTC),
    )

    view = await query()

    assert _points(view)[-1] == (TUE_17, "0.00", "-50.00", "50.00", None)
    assert view.latest_price_date is None
    assert view.data_age is None


async def test_today_is_the_amsterdam_day_so_a_buy_dated_tomorrow_in_utc_counts():
    """23:30Z on 24 Nov is 00:30 on 25 Nov in Amsterdam: a buy dated the 25th is today's, and
    the series runs to the 25th. Buy 10 @ 100 on Tuesday, 1 @ 100 on Wednesday; Latest 101."""
    wed_25 = date(2026, 11, 25)
    query, _, closes, _ = _query(
        [buy(TUE, "10", "100"), buy(wed_25, "1", "100")],
        {SYMBOL: {TUE: "100"}},
        {SYMBOL: "101"},
        now=datetime(2026, 11, 24, 23, 30, tzinfo=UTC),
    )

    view = await query()

    assert _points(view) == [
        (TUE, "1000.00", "1000.00", "0.00", "0.00"),
        (wed_25, "1111.00", "1100.00", "11.00", "1.00"),
    ]
    assert closes.calls[0][1] == DateRange(TUE, wed_25)


async def test_the_latest_price_date_is_the_amsterdam_date_of_the_oldest_price():
    """A price as of 23:30Z on the 24th is from the 25th in Amsterdam."""
    late = datetime(2026, 11, 24, 23, 30, tzinfo=UTC)
    query = PortfolioPerformance(
        CashFlowReader(buy(TUE, "1", "100")),
        FakeCloses({SYMBOL: {TUE: "100"}}),
        LatePrices({SYMBOL: MarketPrice(eur("100"), late, AGE)}),
        FixedClock(datetime(2026, 11, 25, 9, 0, tzinfo=UTC)),
    )

    view = await query()

    assert view.latest_price_date == date(2026, 11, 25)
    assert view.prices_as_of == late


class LatePrices:
    """Fake `LatestPrices` with given prices."""

    def __init__(self, prices: Mapping[SymbolId, MarketPrice]) -> None:
        self._prices = prices

    async def latest(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, MarketPrice]:
        return {s: self._prices[s] for s in symbol_ids if s in self._prices}


async def test_a_first_buy_dated_after_today_still_gives_a_one_point_series_at_the_latest_price():
    """Decision: the series runs to the first Transaction's date, so holdings and the chart
    agree. Today is Tue 24 Nov; the only buy is dated Wed 25 Nov; Latest 101."""
    wed = date(2026, 11, 25)
    query, *_ = _query([buy(wed, "10", "100")], {SYMBOL: {}}, {SYMBOL: "101"}, now=NOW)

    view = await query()

    assert _points(view) == [(wed, "1010.00", "1000.00", "10.00", "1.00")]


async def test_the_shown_difference_is_the_rounded_value_minus_the_rounded_net_invested():
    """Value 0.5 x 100.01 = 50.005 shows 50.00 (half-even); net invested 0.5 x 99.98 = 49.99.
    The unrounded difference 0.015 would show 0.02; the shown figures give 0.01."""
    query, *_ = _query([buy(TUE, "0.5", "99.98")], {SYMBOL: {TUE: "100.01"}}, {SYMBOL: "100.01"})

    view = await query()

    point = view.points[-1]
    assert (str(point.value), str(point.net_invested), str(point.difference)) == (
        "50.00",
        "49.99",
        "0.01",
    )


async def test_a_zero_shown_difference_never_sits_next_to_a_non_zero_percentage():
    """Value 0.5 x 100.01 = 50.005 and net invested 0.5 x 99.99 = 49.995 both show 50.00."""
    query, *_ = _query([buy(TUE, "0.5", "99.99")], {SYMBOL: {TUE: "100.01"}}, {SYMBOL: "100.01"})

    view = await query()

    point = view.points[-1]
    assert (str(point.value), str(point.net_invested), str(point.difference)) == (
        "50.00",
        "50.00",
        "0.00",
    )
    assert str(point.difference_pct) == "0.00"
