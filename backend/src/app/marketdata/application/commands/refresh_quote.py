"""Commands: refresh the delayed quote of one Symbol or of all, within the minimum interval.

Within the interval the stored quote is returned and the provider is not called. A provider error
is never raised: the stored data (the quote, else the last close) comes back flagged stale.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from app.marketdata.application.api import LatestPrice
from app.marketdata.application.errors import (
    ProviderError,
    ProviderUnavailableError,
    SymbolNotFoundError,
)
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.application.ports.outbound.quote_store import QuoteStore
from app.marketdata.application.ports.outbound.settings import MarketDataSettingsReader
from app.marketdata.application.ports.outbound.symbol_reader import SymbolReader
from app.marketdata.application.queries.latest_prices import GetLatestPrices
from app.marketdata.application.queries.views import SymbolView
from app.marketdata.domain.quote import Quote
from app.shared_kernel.clock import Clock
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class QuoteRefresh:
    symbol_id: SymbolId
    latest: LatestPrice | None
    """The newer of the stored quote and the last close; `None` when the Symbol has no price."""
    stale: bool
    """True when the provider could not answer and the stored data is shown instead."""


def _is_fresh(quote: Quote | None, now: datetime, interval: timedelta) -> bool:
    return quote is not None and now - quote.fetched_at < interval


class _Refresher:
    def __init__(
        self,
        provider: MarketDataProvider,
        reader: SymbolReader,
        quotes: QuoteStore,
        settings: MarketDataSettingsReader,
        latest: GetLatestPrices,
        clock: Clock,
    ) -> None:
        self._provider = provider
        self._reader = reader
        self._quotes = quotes
        self._settings = settings
        self._latest = latest
        self._clock = clock

    async def _refresh(self, views: Sequence[SymbolView]) -> list[QuoteRefresh]:
        ids = [SymbolId(view.id) for view in views]
        interval = timedelta(minutes=(await self._settings.get()).min_quote_interval_minutes)
        stored = await self._quotes.get_many(ids)
        now = self._clock.now()
        fetched: dict[SymbolId, Quote] = {}
        stale: set[SymbolId] = set()
        unavailable = False
        for view, symbol_id in zip(views, ids, strict=True):
            if _is_fresh(stored.get(symbol_id), now, interval):
                continue
            if unavailable:  # the provider is down: do not call it again for every Symbol
                stale.add(symbol_id)
                continue
            try:
                quote = await self._provider.quote(view.ticker)
            except ProviderUnavailableError:
                unavailable = True
                stale.add(symbol_id)
            except ProviderError:
                stale.add(symbol_id)
            else:
                fetched[symbol_id] = replace(quote, fetched_at=now)
        if fetched:
            await self._quotes.save_many(fetched)
        latest = await self._latest(ids)
        return [QuoteRefresh(i, latest.get(i), i in stale) for i in ids]


class RefreshQuote(_Refresher):
    async def __call__(self, symbol_id: SymbolId) -> QuoteRefresh:
        view = await self._reader.get(symbol_id)
        if view is None:
            raise SymbolNotFoundError
        [result] = await self._refresh([view])
        return result


class RefreshAllQuotes(_Refresher):
    async def __call__(self) -> list[QuoteRefresh]:
        """Every added Symbol, in ID order; the interval is checked per Symbol."""
        ids = await self._reader.all_ids()
        views: Mapping[SymbolId, SymbolView] = await self._reader.views(ids)
        return await self._refresh([views[i] for i in ids if i in views])
