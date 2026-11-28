"""The marketdata module's published interface, backed by its own database transactions."""

from collections.abc import Callable, Mapping, Sequence

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.marketdata.adapters.outbound.prices import SqlPriceStore
from app.marketdata.adapters.outbound.quotes import SqlPriceReader
from app.marketdata.adapters.outbound.symbol_reader import SqlSymbolReader
from app.marketdata.application.api import (
    LatestPrice,
    ListingSummary,
    PriceHistoryStamp,
    PricePoint,
    PriceSeries,
    SymbolSummary,
)
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.application.queries.latest_prices import GetLatestPrices
from app.marketdata.application.queries.listings_of_isin import ListingsOfIsin
from app.marketdata.application.queries.views import SymbolView
from app.marketdata.domain.symbol import EUR
from app.shared_kernel.clock import Clock
from app.shared_kernel.currency import Currency
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId


def _summary_of(view: SymbolView) -> SymbolSummary:
    return SymbolSummary(
        symbol_id=SymbolId(view.id),
        isin=ISIN(view.isin),
        exchange=view.exchange,
        ticker=view.ticker,
        name=view.name,
        currency=Currency(view.currency),
        backfill_state=view.backfill_state,
    )


class SqlMarketdataApi:
    """`MarketdataApi`: each call runs in a fresh transaction of its own."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        clock: Clock,
        provider: Callable[[], MarketDataProvider | None] = lambda: None,
    ) -> None:
        """`provider` answers the provider of the moment (the one on `app.state`), or None."""
        self._session_factory = session_factory
        self._clock = clock
        self._provider = provider

    async def symbol_summaries(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSummary]:
        async with self._session_factory() as session, session.begin():
            views = await SqlSymbolReader(session).views(symbol_ids)
        return {symbol_id: _summary_of(view) for symbol_id, view in views.items()}

    async def find_symbols_by_isins(
        self, isins: Sequence[ISIN]
    ) -> Mapping[ISIN, Sequence[SymbolSummary]]:
        async with self._session_factory() as session, session.begin():
            by_isin = await SqlSymbolReader(session).views_by_isins(isins)
        return {isin: [_summary_of(v) for v in views] for isin, views in by_isin.items()}

    async def added_symbol_ids(self) -> Sequence[SymbolId]:
        async with self._session_factory() as session, session.begin():
            return await SqlSymbolReader(session).all_ids()

    async def adjusted_close_series(self, symbol_id: SymbolId, period: DateRange) -> PriceSeries:
        return (await self.adjusted_close_series_batch([symbol_id], period))[symbol_id]

    async def adjusted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        async with self._session_factory() as session, session.begin():
            bars = await SqlPriceStore(session).series(symbol_ids, period)
        # Only EUR listings can be added (the Symbol invariant), so every series is in EUR.
        return {
            symbol_id: PriceSeries(
                symbol_id,
                EUR,
                [PricePoint(bar.day, bar.adjusted_close) for bar in bars.get(symbol_id, [])],
            )
            for symbol_id in symbol_ids
        }

    async def quoted_close_series(self, symbol_id: SymbolId, period: DateRange) -> PriceSeries:
        return (await self.quoted_close_series_batch([symbol_id], period))[symbol_id]

    async def quoted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        async with self._session_factory() as session, session.begin():
            bars = await SqlPriceStore(session).series(symbol_ids, period)
        # Only EUR listings can be added (the Symbol invariant), so every series is in EUR.
        return {
            symbol_id: PriceSeries(
                symbol_id,
                EUR,
                [
                    PricePoint(bar.day, bar.quoted_close)
                    for bar in bars.get(symbol_id, [])
                    if bar.quoted_close is not None
                ],
            )
            for symbol_id in symbol_ids
        }

    async def price_history_stamps(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, PriceHistoryStamp]:
        async with self._session_factory() as session, session.begin():
            stamps = await SqlPriceStore(session).stamps(symbol_ids)
        return {
            symbol_id: PriceHistoryStamp(symbol_id, first, last, count)
            for symbol_id, (first, last, count) in stamps.items()
        }

    async def latest_prices(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, LatestPrice]:
        async with self._session_factory() as session, session.begin():
            return await GetLatestPrices(SqlPriceReader(session), self._clock)(symbol_ids)

    async def listings_of_isin(self, isin: ISIN) -> Sequence[ListingSummary]:
        # No transaction: the provider is never called inside one (ADR 0027).
        return await ListingsOfIsin(self._provider())(isin)
