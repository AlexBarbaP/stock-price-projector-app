"""Fakes of the marketdata outbound ports (use-case seam). No test reaches the network.

The ISINs are clearly fake (`ZZTEST...`) and pass the shared-kernel check digit.
"""

import copy
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal

from app.marketdata.application.errors import ProviderError
from app.marketdata.application.ports.outbound.backfill_units import BackfillScope
from app.marketdata.domain.listing import Listing
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.marketdata.domain.symbol import Symbol
from app.ports.events import DomainEvent
from app.shared_kernel.currency import Currency
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId

EUR = Currency("EUR")
USD = Currency("USD")
FAKE_ISIN = "ZZTEST000004"
OTHER_FAKE_ISIN = "ZZTEST000012"
USD_FAKE_ISIN = "ZZTEST000020"


def listing(
    isin: str = FAKE_ISIN,
    exchange: str = "XETR",
    ticker: str = "FAKE.DE",
    name: str = "Fake World Fund",
    currency: Currency = EUR,
) -> Listing:
    return Listing(ISIN(isin), exchange, ticker, name, currency)


class FakeMarketDataProvider:
    """Knows a fixed set of listings; `resolve` raises `ProviderError` for any other."""

    def __init__(
        self,
        *listings: Listing,
        history: Sequence[PriceBar] = (),
        history_error: Exception | None = None,
        during_history: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self._listings = {(item.isin, item.exchange, item.ticker): item for item in listings}
        self.resolved: list[tuple[ISIN, str, str]] = []
        self.search_error: ProviderError | None = None
        self._history = list(history)
        self._history_error = history_error
        self._during_history = during_history
        self.history_requests: list[tuple[str, date]] = []

    async def search(self, query: str) -> list[Listing]:
        """Case-insensitive substring match on name, ticker or ISIN, like a real search box."""
        if self.search_error is not None:
            raise self.search_error
        needle = query.casefold()
        return [
            item
            for item in self._listings.values()
            if needle in item.name.casefold()
            or needle in item.ticker.casefold()
            or needle in item.isin.value.casefold()
        ]

    async def resolve(self, isin: ISIN, exchange: str, ticker: str) -> Listing:
        self.resolved.append((isin, exchange, ticker))
        try:
            return self._listings[(isin, exchange, ticker)]
        except KeyError:
            raise ProviderError("unknown listing") from None

    async def daily_history(self, ticker: str, from_day: date) -> list[PriceBar]:
        self.history_requests.append((ticker, from_day))
        if self._during_history is not None:
            await self._during_history()
        if self._history_error is not None:
            raise self._history_error
        return [bar for bar in self._history if bar.day >= from_day]

    async def quote(self, ticker: str) -> Quote:
        raise NotImplementedError


class InMemorySymbols:
    """Fake `SymbolRepository`. Like a database, it hands out what was stored."""

    def __init__(self) -> None:
        self.stored: dict[SymbolId, Symbol] = {}

    async def add(self, symbol: Symbol) -> None:
        self.stored[symbol.symbol_id] = copy.copy(symbol)

    async def listing_exists(self, isin: ISIN, exchange: str, ticker: str) -> bool:
        return any(
            (s.isin, s.exchange, s.ticker) == (isin, exchange, ticker) for s in self.stored.values()
        )

    async def get(self, symbol_id: SymbolId, *, for_update: bool = False) -> Symbol | None:
        found = self.stored.get(symbol_id)
        return None if found is None else copy.copy(found)

    async def update(self, symbol: Symbol) -> None:
        self.stored[symbol.symbol_id] = copy.copy(symbol)

    async def delete(self, symbol_id: SymbolId) -> bool:
        return self.stored.pop(symbol_id, None) is not None


class InMemoryPrices:
    """Fake `PriceStore`: one close per (Symbol, day)."""

    def __init__(self) -> None:
        self.rows: dict[tuple[SymbolId, date], Decimal] = {}

    async def upsert(self, symbol_id: SymbolId, bars: Sequence[PriceBar]) -> None:
        for bar in bars:
            self.rows[(symbol_id, bar.day)] = bar.adjusted_close

    async def delete_all(self, symbol_id: SymbolId) -> None:
        self.rows = {key: close for key, close in self.rows.items() if key[0] != symbol_id}

    async def series(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, list[PriceBar]]:
        found: dict[SymbolId, list[PriceBar]] = {}
        for (symbol_id, day), close in sorted(self.rows.items(), key=lambda r: r[0][1]):
            if symbol_id in symbol_ids and period.contains(day):
                found.setdefault(symbol_id, []).append(PriceBar(day, close))
        return found


class RecordingPublisher:
    """Fake `EventPublisher`."""

    def __init__(self) -> None:
        self.events: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        self.events.append(event)


class InMemoryUnits:
    """Fake `BackfillUnits`: every scope shares the same stores and records its commits."""

    def __init__(
        self, symbols: InMemorySymbols, prices: InMemoryPrices, publisher: RecordingPublisher
    ) -> None:
        self._scope = BackfillScope(symbols, prices, publisher)

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[BackfillScope]:
        yield self._scope
