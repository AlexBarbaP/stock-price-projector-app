"""Commands: refresh the delayed quote of one Symbol or of all, within the minimum interval.

Within the interval the stored quote is returned and the provider is not called. A provider error
is never raised: the stored data (the quote, else the last close) comes back flagged stale.
A quote not in EUR is refused like a provider error. The provider is called outside any
transaction (ADR 0027), and a quote is stored only for a Symbol that still exists.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from app.marketdata.application.api import LatestPrice
from app.marketdata.application.errors import (
    ProviderError,
    ProviderUnavailableError,
    SymbolNotFoundError,
)
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.application.ports.outbound.quote_units import QuoteUnits
from app.marketdata.application.queries.latest_prices import latest_prices_of
from app.marketdata.application.queries.views import SymbolView
from app.marketdata.domain.quote import Quote
from app.marketdata.domain.symbol import EUR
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
    def __init__(self, provider: MarketDataProvider, units: QuoteUnits, clock: Clock) -> None:
        self._provider = provider
        self._units = units
        self._clock = clock

    async def _refresh(self, views: Sequence[SymbolView]) -> list[QuoteRefresh]:
        ids = [SymbolId(view.id) for view in views]
        async with self._units.begin() as scope:
            interval = timedelta(minutes=(await scope.settings.get()).min_quote_interval_minutes)
            stored = await scope.quotes.get_many(ids)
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
                if quote.price.currency == EUR:
                    fetched[symbol_id] = replace(quote, fetched_at=now)
                else:  # only EUR listings are added: a quote in another currency is not trusted
                    stale.add(symbol_id)
        async with self._units.begin() as scope:
            if fetched:
                # A Symbol removed during the provider calls gets no quote row.
                present = await scope.symbols.views(list(fetched))
                await scope.quotes.save_many({i: q for i, q in fetched.items() if i in present})
            latest = latest_prices_of(await scope.prices.readings(ids), now)
        return [QuoteRefresh(i, latest.get(i), i in stale) for i in ids]


class RefreshQuote(_Refresher):
    async def __call__(self, symbol_id: SymbolId) -> QuoteRefresh:
        async with self._units.begin() as scope:
            view = await scope.symbols.get(symbol_id)
        if view is None:
            raise SymbolNotFoundError
        [result] = await self._refresh([view])
        return result


class RefreshAllQuotes(_Refresher):
    async def __call__(self) -> list[QuoteRefresh]:
        """Every added Symbol, in ID order; the interval is checked per Symbol."""
        async with self._units.begin() as scope:
            ids = await scope.symbols.all_ids()
            views = await scope.symbols.views(ids)
        return await self._refresh([views[i] for i in ids if i in views])
