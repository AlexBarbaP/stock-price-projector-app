"""Quote refresh, latest prices and the market data settings against fakes (use-case seam)."""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import cast
from uuid import UUID

import pytest

from app.marketdata.application.commands.refresh_quote import (
    QuoteRefresh,
    RefreshAllQuotes,
    RefreshQuote,
)
from app.marketdata.application.commands.remove_symbol import RemoveSymbol
from app.marketdata.application.commands.update_settings import UpdateMarketDataSettings
from app.marketdata.application.errors import (
    ProviderError,
    ProviderUnavailableError,
    SymbolNotFoundError,
)
from app.marketdata.application.ports.outbound.price_reader import PriceReader
from app.marketdata.application.queries.get_settings import GetMarketDataSettings
from app.marketdata.application.queries.latest_prices import GetLatestPrices
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.marketdata.domain.settings import DEFAULT_SETTINGS, MarketDataSettings
from app.marketdata.domain.symbol import Symbol
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import (
    EUR,
    FAKE_ISIN,
    USD,
    FakeMarketDataProvider,
    FakeSymbolUsage,
    InMemoryPriceReader,
    InMemoryPrices,
    InMemoryQuotes,
    InMemoryQuoteUnits,
    InMemorySettings,
    InMemorySymbolReader,
    InMemorySymbols,
    RecordingPublisher,
    budget_exhausted,
)
from tests.support.symbol_lock import NoSymbolLock

NOON = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)
ONE = SymbolId(UUID(int=1))
TWO = SymbolId(UUID(int=2))


def _quote(price: str, as_of: datetime, fetched_at: datetime | None = None) -> Quote:
    return Quote(Money(Decimal(price), EUR), as_of, fetched_at or as_of)


class World:
    """The fakes of the quote use cases wired together."""

    def __init__(self, now: datetime = NOON, settings: MarketDataSettings = DEFAULT_SETTINGS):
        self.clock = FixedClock(now)
        self.symbols = InMemorySymbols()
        self.prices = InMemoryPrices()
        self.quotes = InMemoryQuotes()
        self.settings = InMemorySettings(settings)
        self.reader = InMemorySymbolReader(self.symbols)
        self.price_reader = InMemoryPriceReader(self.quotes, self.prices)
        self.provider = FakeMarketDataProvider()

    async def add_symbol(self, n: int, ticker: str) -> SymbolId:
        symbol_id = SymbolId(UUID(int=n))
        await self.symbols.add(Symbol(symbol_id, ISIN(FAKE_ISIN), "XETR", ticker, f"Fund {n}", EUR))
        return symbol_id

    def latest(self) -> GetLatestPrices:
        return GetLatestPrices(cast(PriceReader, self.price_reader), self.clock)

    def units(self) -> InMemoryQuoteUnits:
        return InMemoryQuoteUnits(self.reader, self.quotes, self.price_reader, self.settings)

    def refresh(self) -> RefreshQuote:
        return RefreshQuote(self.provider, self.units(), self.clock)

    def refresh_all(self) -> RefreshAllQuotes:
        return RefreshAllQuotes(self.provider, self.units(), self.clock)


def _price_of(refresh: QuoteRefresh) -> Decimal:
    assert refresh.latest is not None
    return refresh.latest.price.amount


# --- RefreshQuote: the minimum interval ---


async def test_a_refresh_14_59_after_the_last_one_makes_no_provider_call():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    stored = _quote("10.0000", NOON - timedelta(minutes=14, seconds=59))
    w.quotes.rows[symbol_id] = stored

    result = await w.refresh()(symbol_id)

    assert w.provider.quote_requests == []
    assert result.stale is False
    assert result.latest is not None
    assert result.latest.price == Money(Decimal("10.0000"), EUR)


async def test_a_refresh_15_01_after_the_last_one_asks_the_provider_and_stores_the_quote():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    w.quotes.rows[symbol_id] = _quote("10.0000", NOON - timedelta(minutes=15, seconds=1))
    fresh = _quote("11.5000", NOON - timedelta(minutes=15))
    w.provider.quotes["FAKE.DE"] = fresh

    result = await w.refresh()(symbol_id)

    assert w.provider.quote_requests == ["FAKE.DE"]
    assert w.quotes.rows[symbol_id].price == Money(Decimal("11.5000"), EUR)
    assert result.stale is False
    assert result.latest is not None
    assert result.latest.price == Money(Decimal("11.5000"), EUR)
    assert result.latest.source == "quote"


async def test_the_fetched_at_of_a_stored_quote_is_the_clock_not_the_providers_stamp():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    w.provider.quotes["FAKE.DE"] = _quote(
        "11.0000", NOON - timedelta(hours=1), fetched_at=NOON - timedelta(days=9)
    )

    await w.refresh()(symbol_id)

    assert w.quotes.rows[symbol_id].fetched_at == NOON
    assert w.quotes.rows[symbol_id].as_of == NOON - timedelta(hours=1)


async def test_the_first_refresh_with_no_stored_quote_asks_the_provider():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    w.provider.quotes["FAKE.DE"] = _quote("9.0000", NOON)

    await w.refresh()(symbol_id)

    assert w.provider.quote_requests == ["FAKE.DE"]


async def test_the_interval_follows_the_stored_setting():
    w = World(settings=MarketDataSettings(60, time(18, 30)))
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    w.quotes.rows[symbol_id] = _quote("10.0000", NOON - timedelta(minutes=30))
    w.provider.quotes["FAKE.DE"] = _quote("12.0000", NOON)

    await w.refresh()(symbol_id)
    assert w.provider.quote_requests == []

    w.settings.current = MarketDataSettings(10, time(18, 30))
    await w.refresh()(symbol_id)
    assert w.provider.quote_requests == ["FAKE.DE"]


async def test_refreshing_an_unknown_symbol_is_refused():
    w = World()

    with pytest.raises(SymbolNotFoundError):
        await w.refresh()(ONE)


# --- RefreshQuote: the stored-data fallback ---


@pytest.mark.parametrize("error", [ProviderError("bad"), ProviderUnavailableError("down")])
async def test_a_provider_error_returns_the_stored_quote_flagged_stale(error: ProviderError):
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    as_of = NOON - timedelta(hours=2)
    w.quotes.rows[symbol_id] = _quote("10.0000", as_of)
    w.provider.quote_error = error

    result = await w.refresh()(symbol_id)

    assert result.stale is True
    assert result.latest is not None
    assert result.latest.price == Money(Decimal("10.0000"), EUR)
    assert result.latest.source == "quote"
    assert result.latest.data_age == timedelta(hours=2)
    assert w.quotes.rows[symbol_id].as_of == as_of


async def test_a_provider_error_without_a_quote_falls_back_to_the_last_close():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    await w.prices.upsert(symbol_id, [PriceBar(date(2026, 11, 20), Decimal("42.5000"))])
    w.provider.quote_error = ProviderUnavailableError("down")

    result = await w.refresh()(symbol_id)

    assert result.stale is True
    assert result.latest is not None
    assert result.latest.source == "close"
    assert result.latest.price == Money(Decimal("42.5000"), EUR)
    assert result.latest.data_age == NOON - datetime(2026, 11, 20, 16, 30, tzinfo=UTC)


async def test_a_provider_error_with_no_stored_price_gives_no_latest_and_stale():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    w.provider.quote_error = ProviderError("bad")

    result = await w.refresh()(symbol_id)

    assert result.stale is True
    assert result.latest is None


# --- latest_prices ---


async def test_the_latest_price_is_the_newer_of_the_quote_and_the_last_close():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    await w.prices.upsert(symbol_id, [PriceBar(date(2026, 11, 23), Decimal("40.0000"))])
    w.quotes.rows[symbol_id] = _quote("41.0000", datetime(2026, 11, 24, 10, 0, tzinfo=UTC))

    [latest] = (await w.latest()([symbol_id])).values()
    assert (latest.source, latest.price.amount) == ("quote", Decimal("41.0000"))
    assert latest.data_age == timedelta(hours=2)

    w.quotes.rows[symbol_id] = _quote("39.0000", datetime(2026, 11, 20, 10, 0, tzinfo=UTC))
    [latest] = (await w.latest()([symbol_id])).values()
    assert (latest.source, latest.price.amount) == ("close", Decimal("40.0000"))
    assert latest.as_of == datetime(2026, 11, 23, 16, 30, tzinfo=UTC)
    assert latest.data_age == timedelta(hours=19, minutes=30)


async def test_a_morning_quote_loses_to_the_close_of_the_same_day_and_a_later_quote_wins():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    await w.prices.upsert(symbol_id, [PriceBar(date(2026, 11, 24), Decimal("40.0000"))])
    w.quotes.rows[symbol_id] = _quote("41.0000", datetime(2026, 11, 24, 9, 0, tzinfo=UTC))

    [latest] = (await w.latest()([symbol_id])).values()
    assert (latest.source, latest.price.amount) == ("close", Decimal("40.0000"))
    assert latest.as_of == datetime(2026, 11, 24, 16, 30, tzinfo=UTC)

    # 17:45 Amsterdam (CET) is 16:45 UTC: after the 17:30 close.
    w.quotes.rows[symbol_id] = _quote("41.0000", datetime(2026, 11, 24, 16, 45, tzinfo=UTC))
    [latest] = (await w.latest()([symbol_id])).values()
    assert latest.source == "quote"


async def test_in_summer_time_the_close_is_1530_utc():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    await w.prices.upsert(symbol_id, [PriceBar(date(2026, 7, 15), Decimal("40.0000"))])
    w.quotes.rows[symbol_id] = _quote("41.0000", datetime(2026, 7, 15, 9, 0, tzinfo=UTC))

    [latest] = (await w.latest()([symbol_id])).values()
    # 17:30 CEST (UTC+2) is 15:30 UTC.
    assert (latest.source, latest.as_of) == ("close", datetime(2026, 7, 15, 15, 30, tzinfo=UTC))

    # 17:45 CEST is 15:45 UTC: after the close.
    w.quotes.rows[symbol_id] = _quote("41.0000", datetime(2026, 7, 15, 15, 45, tzinfo=UTC))
    [latest] = (await w.latest()([symbol_id])).values()
    assert latest.source == "quote"


async def test_latest_prices_omit_symbols_with_no_price_and_read_once_for_any_batch():
    w = World()
    priced = await w.add_symbol(1, "A.DE")
    bare = await w.add_symbol(2, "B.DE")
    w.quotes.rows[priced] = _quote("5.0000", NOON)

    latest = await w.latest()([priced, bare])

    assert set(latest) == {priced}
    assert latest[priced].symbol_id == priced
    assert w.price_reader.reads == 1


async def test_latest_prices_of_no_symbols_is_empty():
    assert await World().latest()([]) == {}


# --- RefreshAllQuotes ---


async def test_refresh_all_respects_the_interval_per_symbol():
    w = World()
    due = await w.add_symbol(1, "DUE.DE")
    fresh = await w.add_symbol(2, "FRESH.DE")
    w.quotes.rows[due] = _quote("1.0000", NOON - timedelta(minutes=20))
    w.quotes.rows[fresh] = _quote("2.0000", NOON - timedelta(minutes=5))
    w.provider.quotes["DUE.DE"] = _quote("1.5000", NOON)
    w.provider.quotes["FRESH.DE"] = _quote("2.5000", NOON)

    results = await w.refresh_all()()

    assert w.provider.quote_requests == ["DUE.DE"]
    by_id = {r.symbol_id: r for r in results}
    assert [r.stale for r in results] == [False, False]
    assert _price_of(by_id[due]) == Decimal("1.5000")
    assert _price_of(by_id[fresh]) == Decimal("2.0000")


async def test_refresh_all_flags_a_failing_symbol_stale_and_still_refreshes_the_others():
    w = World()
    bad = await w.add_symbol(1, "BAD.DE")
    good = await w.add_symbol(2, "GOOD.DE")
    w.quotes.rows[bad] = _quote("1.0000", NOON - timedelta(hours=3))
    w.provider.quotes["GOOD.DE"] = _quote("2.0000", NOON)

    results = {r.symbol_id: r for r in await w.refresh_all()()}

    assert results[bad].stale is True
    assert _price_of(results[bad]) == Decimal("1.0000")
    assert results[good].stale is False


async def test_refresh_all_stops_calling_an_unavailable_provider():
    w = World()
    for n in (1, 2, 3):
        await w.add_symbol(n, f"S{n}.DE")
    w.provider.quote_error = ProviderUnavailableError("down")

    results = await w.refresh_all()()

    assert len(w.provider.quote_requests) == 1
    assert [r.stale for r in results] == [True, True, True]


async def test_refresh_all_loads_symbols_and_quotes_in_a_constant_number_of_queries():
    w = World()
    for n in range(1, 11):
        await w.add_symbol(n, f"S{n}.DE")
        w.provider.quotes[f"S{n}.DE"] = _quote("3.0000", NOON)

    results = await w.refresh_all()()

    assert len(results) == 10
    assert len(w.provider.quote_requests) == 10
    # Symbols are read before the provider calls and checked again before the write.
    assert (w.reader.view_reads, w.quotes.reads, w.quotes.writes, w.price_reader.reads) == (
        2,
        1,
        1,
        1,
    )


async def test_refresh_all_with_no_symbols_is_empty():
    assert await World().refresh_all()() == []


# --- Market data settings ---


async def test_the_settings_default_to_15_minutes_and_18_30():
    assert MarketDataSettings(15, time(18, 30)) == DEFAULT_SETTINGS
    assert await GetMarketDataSettings(InMemorySettings())() == DEFAULT_SETTINGS


async def test_updating_the_settings_stores_them():
    settings = InMemorySettings()

    saved = await UpdateMarketDataSettings(settings)(MarketDataSettings(1440, time(7, 5)))

    assert saved == MarketDataSettings(1440, time(7, 5))
    assert await GetMarketDataSettings(settings)() == MarketDataSettings(1440, time(7, 5))


@pytest.mark.parametrize("minutes", [0, -1, 1441])
def test_an_interval_outside_1_to_1440_minutes_is_refused(minutes: int):
    with pytest.raises(InvalidValueError):
        MarketDataSettings(minutes, time(18, 30))


def test_a_job_time_with_a_time_zone_or_seconds_is_refused():
    with pytest.raises(InvalidValueError):
        MarketDataSettings(15, time(18, 30, tzinfo=UTC))
    with pytest.raises(InvalidValueError):
        MarketDataSettings(15, time(18, 30, 15))


# --- RemoveSymbol drops the quote ---


async def test_removing_a_symbol_also_deletes_its_quote():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    other = await w.add_symbol(2, "OTHER.DE")
    w.quotes.rows[symbol_id] = _quote("1.0000", NOON)
    w.quotes.rows[other] = _quote("2.0000", NOON)

    await RemoveSymbol(
        w.symbols,
        w.prices,
        w.quotes,
        RecordingPublisher(),
        w.clock,
        SequentialIdGenerator(),
        FakeSymbolUsage(),
        NoSymbolLock(),
    )(symbol_id)

    assert set(w.quotes.rows) == {other}


async def test_an_exhausted_budget_falls_back_to_the_stored_data():
    w = World()
    first = await w.add_symbol(1, "FAKE.DE")
    await w.add_symbol(2, "OTHER.DE")
    await w.prices.upsert(first, [PriceBar(date(2026, 11, 20), Decimal("42.5000"))])
    w.provider.quote_error = budget_exhausted()

    results = await w.refresh_all()()

    assert [r.stale for r in results] == [True, True]
    assert results[0].latest is not None and results[0].latest.source == "close"
    assert results[0].latest.data_age == NOON - datetime(2026, 11, 20, 16, 30, tzinfo=UTC)


async def test_no_provider_call_happens_inside_an_open_scope():
    w = World()
    await w.add_symbol(1, "FAKE.DE")
    units = w.units()
    open_during_call: list[int] = []

    class _Provider(FakeMarketDataProvider):
        async def quote(self, ticker: str) -> Quote:
            open_during_call.append(units.open_scopes)
            return _quote("3.0000", NOON)

    await RefreshAllQuotes(_Provider(), units, w.clock)()

    assert open_during_call == [0]


async def test_a_quote_in_another_currency_is_refused_and_the_stored_data_flagged_stale():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    w.provider.quotes["FAKE.DE"] = Quote(Money(Decimal("3.0000"), USD), NOON, NOON)

    result = await w.refresh()(symbol_id)

    assert result.stale is True
    assert w.quotes.rows == {}


async def test_a_symbol_removed_during_the_provider_call_gets_no_quote_row():
    w = World()
    symbol_id = await w.add_symbol(1, "FAKE.DE")
    other = await w.add_symbol(2, "OTHER.DE")

    class _Provider(FakeMarketDataProvider):
        async def quote(self, ticker: str) -> Quote:
            await w.symbols.delete(symbol_id)
            return _quote("3.0000", NOON)

    await RefreshAllQuotes(_Provider(), w.units(), w.clock)()

    assert set(w.quotes.rows) == {other}
