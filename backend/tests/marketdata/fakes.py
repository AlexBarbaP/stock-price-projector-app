"""Fakes of the marketdata outbound ports (use-case seam). No test reaches the network.

The ISINs are clearly fake (`ZZTEST...`) and pass the shared-kernel check digit.
"""

import copy
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping, Sequence
from contextlib import asynccontextmanager
from datetime import date, datetime
from decimal import Decimal

from app.marketdata.application.errors import (
    ProviderError,
    ProviderUnavailableError,
    UnavailableReason,
)
from app.marketdata.application.ports.outbound.backfill_units import BackfillScope
from app.marketdata.application.ports.outbound.daily_price_units import DailyPriceScope
from app.marketdata.application.ports.outbound.price_reader import PriceReading
from app.marketdata.application.ports.outbound.quote_units import QuoteScope
from app.marketdata.application.ports.outbound.symbol_read_units import SymbolReadScope
from app.marketdata.application.ports.outbound.symbol_reader import SymbolCursor
from app.marketdata.application.ports.outbound.symbol_units import SymbolScope
from app.marketdata.application.queries.views import SymbolView
from app.marketdata.domain.job_run import JobRun, JobRunStatus
from app.marketdata.domain.latest_price import newest
from app.marketdata.domain.listing import Listing, ListingKey
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.marketdata.domain.settings import DEFAULT_SETTINGS, MarketDataSettings
from app.marketdata.domain.symbol import Symbol
from app.marketdata.domain.venue import venue_name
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
        quotes: Mapping[str, Quote] | None = None,
        quote_error: ProviderError | None = None,
    ) -> None:
        self._listings = {(item.isin, item.exchange, item.ticker): item for item in listings}
        self.resolved: list[tuple[ISIN, str, str]] = []
        self.search_error: ProviderError | None = None
        self._history = list(history)
        self._history_error = history_error
        self._during_history = during_history
        self.history_requests: list[tuple[str, date]] = []
        self._ticker_errors: dict[str, ProviderError] = {}
        self.quotes = dict(quotes or {})
        self.quote_error = quote_error
        self.quote_requests: list[str] = []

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
        if ticker in self._ticker_errors:
            raise self._ticker_errors[ticker]
        if self._history_error is not None:
            raise self._history_error
        return [bar for bar in self._history if bar.day >= from_day]

    def clear_history_error(self) -> None:
        self._history_error = None

    def fail_ticker(self, ticker: str, error: ProviderError) -> None:
        """`daily_history` for this ticker raises `error`; other tickers are unaffected."""
        self._ticker_errors[ticker] = error

    def clear_ticker_failures(self) -> None:
        self._ticker_errors.clear()

    def set_during_history(self, hook: Callable[[], Awaitable[None]]) -> None:
        self._during_history = hook

    async def quote(self, ticker: str) -> Quote:
        self.quote_requests.append(ticker)
        if self.quote_error is not None:
            raise self.quote_error
        try:
            return self.quotes[ticker]
        except KeyError:
            raise ProviderError("no quote") from None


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
        """Adjusted closes."""
        self.quoted: dict[tuple[SymbolId, date], Decimal] = {}
        self.upsert_many_calls = 0
        self.fill_attempts: dict[SymbolId, date] = {}

    async def mark_quoted_fill_attempted(self, symbol_id: SymbolId, through: date) -> None:
        self.fill_attempts[symbol_id] = max(through, self.fill_attempts.get(symbol_id, through))

    async def upsert(self, symbol_id: SymbolId, bars: Sequence[PriceBar]) -> None:
        for bar in bars:
            self.rows[(symbol_id, bar.day)] = bar.adjusted_close
            if bar.quoted_close is not None:
                self.quoted[(symbol_id, bar.day)] = bar.quoted_close

    async def upsert_many(self, bars_by_symbol: Mapping[SymbolId, Sequence[PriceBar]]) -> None:
        self.upsert_many_calls += 1
        for symbol_id, bars in bars_by_symbol.items():
            await self.upsert(symbol_id, bars)

    async def last_days(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, date]:
        found: dict[SymbolId, date] = {}
        for sid, day in self.rows:
            if sid in symbol_ids and day > found.get(sid, date.min):
                found[sid] = day
        return found

    async def symbols_lacking_quoted_closes(self) -> Sequence[SymbolId]:
        lacking = {
            key[0]
            for key in self.rows
            if key not in self.quoted and key[1] > self.fill_attempts.get(key[0], date.min)
        }
        return sorted(lacking, key=lambda i: i.value)

    async def delete_all(self, symbol_id: SymbolId) -> None:
        self.rows = {key: close for key, close in self.rows.items() if key[0] != symbol_id}
        self.quoted = {key: close for key, close in self.quoted.items() if key[0] != symbol_id}

    async def series(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, list[PriceBar]]:
        found: dict[SymbolId, list[PriceBar]] = {}
        for (symbol_id, day), close in sorted(self.rows.items(), key=lambda r: r[0][1]):
            if symbol_id in symbol_ids and period.contains(day):
                quoted = self.quoted.get((symbol_id, day))
                found.setdefault(symbol_id, []).append(PriceBar(day, close, quoted))
        return found


class FakeSymbolUsage:
    """Fake `SymbolUsage`: the Symbols named here are in use."""

    def __init__(self, *in_use: SymbolId) -> None:
        self._in_use = set(in_use)

    async def in_use(self, symbol_id: SymbolId) -> bool:
        return symbol_id in self._in_use


class RecordingPublisher:
    """Fake `EventPublisher`."""

    def __init__(self) -> None:
        self.events: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        self.events.append(event)

    async def publish_all(self, events: Sequence[DomainEvent]) -> None:
        self.events.extend(events)


class InMemoryUnits:
    """Fake `BackfillUnits`: every scope shares the same stores and records its commits."""

    def __init__(
        self,
        symbols: InMemorySymbols,
        prices: InMemoryPrices,
        publisher: RecordingPublisher,
        settings: InMemorySettings | None = None,
    ) -> None:
        self._scope = BackfillScope(symbols, prices, publisher, settings or InMemorySettings())

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[BackfillScope]:
        yield self._scope


class InMemoryQuotes:
    """Fake `QuoteStore`: one quote per Symbol; counts its calls."""

    def __init__(self) -> None:
        self.rows: dict[SymbolId, Quote] = {}
        self.reads = 0
        self.writes = 0

    async def get_many(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, Quote]:
        self.reads += 1
        return {i: self.rows[i] for i in symbol_ids if i in self.rows}

    async def save_many(self, quotes: Mapping[SymbolId, Quote]) -> None:
        self.writes += 1
        self.rows.update(quotes)

    async def delete(self, symbol_id: SymbolId) -> None:
        self.rows.pop(symbol_id, None)


class InMemoryPriceReader:
    """Fake `PriceReader` over the fake quote and price stores; counts its calls."""

    def __init__(self, quotes: InMemoryQuotes, prices: InMemoryPrices) -> None:
        self._quotes = quotes
        self._prices = prices
        self.reads = 0
        self.read_ids: list[list[SymbolId]] = []
        self.oldest_reads = 0

    async def oldest_as_of(self) -> datetime | None:
        self.oldest_reads += 1
        stamps: list[datetime] = []
        for symbol_id in {i for i, _ in self._prices.rows} | set(self._quotes.rows):
            days = [d for (sid, d) in self._prices.rows if sid == symbol_id]
            close = PriceBar(max(days), self._prices.rows[(symbol_id, max(days))]) if days else None
            latest = newest(self._quotes.rows.get(symbol_id), close, EUR)
            if latest is not None:
                stamps.append(latest.as_of)
        return min(stamps, default=None)

    async def readings(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, PriceReading]:
        self.reads += 1
        self.read_ids.append(list(symbol_ids))
        found: dict[SymbolId, PriceReading] = {}
        for symbol_id in symbol_ids:
            days = [day for (sid, day) in self._prices.rows if sid == symbol_id]
            close = None
            if days:
                last = max(days)
                close = PriceBar(last, self._prices.rows[(symbol_id, last)])
            quote = self._quotes.rows.get(symbol_id)
            if quote is not None or close is not None:
                found[symbol_id] = PriceReading(quote, close)
        return found


class InMemorySymbolReader:
    """Fake `SymbolReader` over `InMemorySymbols`; counts the batch reads."""

    def __init__(self, symbols: InMemorySymbols) -> None:
        self._symbols = symbols
        self.view_reads = 0
        self.listing_lookups = 0

    @staticmethod
    def _view(symbol: Symbol) -> SymbolView:
        return SymbolView(
            id=symbol.symbol_id.value,
            isin=symbol.isin.value,
            exchange=symbol.exchange,
            exchange_name=venue_name(symbol.exchange),
            ticker=symbol.ticker,
            name=symbol.name,
            currency=symbol.currency.code,
            first_trading_date=symbol.first_trading_date,
            backfill_state=symbol.backfill_state,
            backfill_finished_at=symbol.backfill_finished_at,
        )

    async def get(self, symbol_id: SymbolId) -> SymbolView | None:
        found = self._symbols.stored.get(symbol_id)
        return None if found is None else self._view(found)

    async def views(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, SymbolView]:
        self.view_reads += 1
        return {
            i: self._view(self._symbols.stored[i]) for i in symbol_ids if i in self._symbols.stored
        }

    async def views_by_isins(self, isins: Sequence[ISIN]) -> Mapping[ISIN, Sequence[SymbolView]]:
        found: dict[ISIN, list[SymbolView]] = {}
        for symbol in sorted(self._symbols.stored.values(), key=lambda s: s.symbol_id.value):
            if symbol.isin in isins:
                found.setdefault(symbol.isin, []).append(self._view(symbol))
        return found

    async def all_ids(self) -> Sequence[SymbolId]:
        return sorted(self._symbols.stored, key=lambda i: i.value)

    async def page(self, *, after: SymbolCursor | None, limit: int) -> list[SymbolView]:
        views = sorted(
            (self._view(s) for s in self._symbols.stored.values()),
            key=lambda v: (v.name.lower(), v.id),
        )
        if after is not None:
            views = [
                v
                for v in views
                if (v.name.lower(), v.id) > (after.name.lower(), after.symbol_id.value)
            ]
        return views[:limit]

    async def symbol_ids_of_listings(
        self, listings: Sequence[ListingKey]
    ) -> Mapping[ListingKey, SymbolId]:
        self.listing_lookups += 1
        found = {
            ListingKey(s.isin, s.exchange, s.ticker): s.symbol_id
            for s in self._symbols.stored.values()
        }
        return {key: found[key] for key in listings if key in found}


class InMemorySettings:
    """Fake `MarketDataSettingsRepository` and `MarketDataSettingsReader`."""

    def __init__(self, settings: MarketDataSettings = DEFAULT_SETTINGS) -> None:
        self.current = settings

    async def get(self) -> MarketDataSettings:
        return self.current

    async def save(self, settings: MarketDataSettings) -> None:
        self.current = settings


class InMemoryJobRuns:
    """Fake `JobRunRepository`."""

    def __init__(self) -> None:
        self.runs: list[JobRun] = []

    async def add(self, run: JobRun) -> bool:
        """Like the table: one run per trading day; a succeeded one is never replaced."""
        for index, existing in enumerate(self.runs):
            if existing.trading_day == run.trading_day:
                if existing.status is JobRunStatus.SUCCEEDED:
                    return False
                self.runs[index] = run
                return True
        self.runs.append(run)
        return True

    async def last_succeeded_day(self) -> date | None:
        days = [r.trading_day for r in self.runs if r.status is JobRunStatus.SUCCEEDED]
        return max(days, default=None)


class InMemoryDailyUnits:
    """Fake `DailyPriceUnits`: every scope shares the stores; counts the scopes opened."""

    def __init__(
        self,
        symbols: InMemorySymbols,
        prices: InMemoryPrices,
        job_runs: InMemoryJobRuns,
        settings: InMemorySettings,
        publisher: RecordingPublisher,
    ) -> None:
        self._scope = DailyPriceScope(
            InMemorySymbolReader(symbols), prices, job_runs, settings, publisher
        )
        self.open_scopes = 0

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[DailyPriceScope]:
        self.open_scopes += 1
        try:
            yield self._scope
        finally:
            self.open_scopes -= 1


class InMemoryQuoteUnits:
    """Fake `QuoteUnits`: every scope shares the stores; counts the scopes open at a time."""

    def __init__(
        self,
        symbols: InMemorySymbolReader,
        quotes: InMemoryQuotes,
        prices: InMemoryPriceReader,
        settings: InMemorySettings,
    ) -> None:
        self._scope = QuoteScope(symbols, quotes, prices, settings)
        self.open_scopes = 0

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[QuoteScope]:
        self.open_scopes += 1
        try:
            yield self._scope
        finally:
            self.open_scopes -= 1


class RecordingNotices:
    """`ProviderNotices` that keeps the (reason, until) pairs it was told to announce."""

    def __init__(self) -> None:
        self.announced: list[tuple[UnavailableReason, datetime | None]] = []

    async def unavailable(self, reason: UnavailableReason, until: datetime | None) -> None:
        self.announced.append((reason, until))


def budget_exhausted(announce: bool = True) -> ProviderUnavailableError:
    return ProviderUnavailableError(
        "budget spent", reason=UnavailableReason.BUDGET_EXHAUSTED, announce=announce
    )


class InMemorySymbolUnits:
    """Every scope shares the same in-memory symbols and publisher."""

    def __init__(self, symbols: InMemorySymbols, publisher: RecordingPublisher | None = None):
        self.symbols = symbols
        self.publisher = publisher or RecordingPublisher()
        self.reader = InMemorySymbolReader(symbols)

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[SymbolScope]:
        yield SymbolScope(self.symbols, self.reader, self.publisher)


class InMemorySymbolReadUnits:
    def __init__(self, reader: InMemorySymbolReader) -> None:
        self.reader = reader

    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[SymbolReadScope]:
        yield SymbolReadScope(self.reader)
