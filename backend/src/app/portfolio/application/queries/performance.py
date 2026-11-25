"""Query: the daily performance series, Portfolio value against Net invested (spec 06).

One read-model query for the Transactions (the cash-flow read), one batch close-series call and
one Latest-price call; the pure domain builds the series and this boundary rounds it once.
"""

from collections.abc import Mapping, Sequence
from zoneinfo import ZoneInfo

from app.portfolio.application.ports.outbound.close_prices import ClosePrices, DailyClose
from app.portfolio.application.ports.outbound.latest_prices import LatestPrices, MarketPrice
from app.portfolio.application.ports.outbound.transaction_read_model import TransactionReadModel
from app.portfolio.application.queries.views import (
    PerformanceRow,
    PerformanceView,
    TransactionRow,
)
from app.portfolio.domain.performance import (
    DatedTransaction,
    PerformancePoint,
    PerformanceSeries,
    performance_series,
)
from app.portfolio.domain.transaction import TransactionType
from app.shared_kernel.clock import Clock
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.rounding import round_money, round_percent
from app.shared_kernel.symbol_id import SymbolId

_TRADES = (TransactionType.BUY, TransactionType.SELL)
_EMPTY = PerformanceView(
    points=[], latest_price_date=None, prices_as_of=None, data_age=None, missing_prices=[]
)
OWNER_ZONE = ZoneInfo("Europe/Amsterdam")
"""The owner's time zone: "today" and the price date are Amsterdam days, as the owner enters
trade dates and the brokers export them (the Clock's `today()` is the UTC date)."""


def _dated(row: TransactionRow) -> DatedTransaction:
    return DatedTransaction(
        trade_date=row.trade_date,
        type=row.type,
        symbol_id=row.symbol_id,
        quantity=row.quantity,
        gross_amount=row.amount,
        fees=row.fees,
    )


def _row(point: PerformancePoint) -> PerformanceRow:
    pct = point.difference_pct
    return PerformanceRow(
        day=point.day,
        value=round_money(point.value.amount),
        net_invested=round_money(point.net_invested.amount),
        difference=round_money(point.difference.amount),
        difference_pct=None if pct is None else round_percent(pct),
    )


def _oldest_used(
    series: PerformanceSeries, prices: Mapping[SymbolId, MarketPrice]
) -> MarketPrice | None:
    """The oldest Latest price among the Symbols held today: how stale the last point may be."""
    used = [prices[s] for s in series.held if s in prices]
    return min(used, key=lambda p: p.as_of, default=None)


def _view(series: PerformanceSeries, prices: Mapping[SymbolId, MarketPrice]) -> PerformanceView:
    oldest = _oldest_used(series, prices)
    return PerformanceView(
        points=[_row(p) for p in series.points],
        latest_price_date=None if oldest is None else oldest.as_of.astimezone(OWNER_ZONE).date(),
        prices_as_of=None if oldest is None else oldest.as_of,
        data_age=None if oldest is None else oldest.data_age,
        missing_prices=list(series.missing_prices),
    )


class PortfolioPerformance:
    def __init__(
        self,
        reader: TransactionReadModel,
        closes: ClosePrices,
        prices: LatestPrices,
        clock: Clock,
    ) -> None:
        self._reader = reader
        self._closes = closes
        self._prices = prices
        self._clock = clock

    async def __call__(self) -> PerformanceView:
        """The series from the first Transaction to today (the Amsterdam day); empty (and no
        price call) for an empty wallet."""
        today = self._clock.now().astimezone(OWNER_ZONE).date()
        transactions = [_dated(r) for r in await self._reader.cash_flows(None)]
        if not transactions:
            return _EMPTY
        first = min(t.trade_date for t in transactions)
        if first > today:
            return _EMPTY
        symbol_ids = _traded(transactions)
        closes: Mapping[SymbolId, Sequence[DailyClose]] = {}
        prices: Mapping[SymbolId, MarketPrice] = {}
        if symbol_ids:
            closes = await self._closes.series(symbol_ids, DateRange(first, today))
            prices = await self._prices.latest(symbol_ids)
        series = performance_series(
            transactions, closes, {s: p.price.amount for s, p in prices.items()}, today
        )
        return _view(series, prices)


def _traded(transactions: Sequence[DatedTransaction]) -> list[SymbolId]:
    """Every Symbol bought or sold, once, in first-seen order."""
    return list(
        dict.fromkeys(
            t.symbol_id for t in transactions if t.type in _TRADES and t.symbol_id is not None
        )
    )
