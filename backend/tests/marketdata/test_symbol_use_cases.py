"""AddSymbol and RemoveSymbol against in-memory fakes (use-case seam)."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

import pytest

from app.marketdata.application.api import SymbolAdded, SymbolRemoved
from app.marketdata.application.commands.add_symbol import AddSymbol
from app.marketdata.application.commands.remove_symbol import RemoveSymbol
from app.marketdata.application.errors import (
    ListingMismatchError,
    ProviderError,
    ProviderUnavailableError,
    SymbolAlreadyAddedError,
    SymbolInUseError,
    SymbolNotFoundError,
)
from app.marketdata.application.queries.search_symbols import SearchSymbols
from app.marketdata.application.queries.views import ListingView
from app.marketdata.domain.errors import NonEurListingError
from app.marketdata.domain.listing import Listing
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.symbol import BackfillState, Symbol
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import (
    EUR,
    FAKE_ISIN,
    OTHER_FAKE_ISIN,
    USD,
    USD_FAKE_ISIN,
    FakeMarketDataProvider,
    FakeSymbolUsage,
    InMemoryPrices,
    InMemoryQuotes,
    InMemorySymbolReadUnits,
    InMemorySymbols,
    InMemorySymbolUnits,
    RecordingPublisher,
    listing,
)
from tests.support.symbol_lock import NoSymbolLock

AT = datetime(2026, 11, 24, 9, 30, tzinfo=UTC)
FAKE = ISIN(FAKE_ISIN)


def _add_symbol(
    provider: FakeMarketDataProvider, symbols: InMemorySymbols, publisher: RecordingPublisher
) -> AddSymbol:
    units = InMemorySymbolUnits(symbols, publisher)
    return AddSymbol(provider, units, FixedClock(AT), SequentialIdGenerator())


async def test_adding_a_listing_stores_a_pending_symbol_and_publishes_symbol_added():
    provider = FakeMarketDataProvider(listing())
    symbols, publisher = InMemorySymbols(), RecordingPublisher()

    symbol = await _add_symbol(provider, symbols, publisher)(FAKE, "XETR", "FAKE.DE")

    assert symbol.symbol_id == SymbolId(UUID(int=1))
    assert (symbol.isin, symbol.exchange, symbol.ticker) == (FAKE, "XETR", "FAKE.DE")
    assert symbol.name == "Fake World Fund"
    assert symbol.backfill_state is BackfillState.PENDING
    assert symbol.first_trading_date is None
    assert list(symbols.stored) == [symbol.symbol_id]
    [event] = publisher.events
    assert isinstance(event, SymbolAdded)
    assert event.symbol_id == UUID(int=1)
    assert (event.isin, event.exchange, event.ticker) == (FAKE_ISIN, "XETR", "FAKE.DE")
    assert event.occurred_at == AT


async def test_the_listing_is_re_resolved_at_the_provider():
    provider = FakeMarketDataProvider(listing(name="Name at the provider"))

    symbol = await _add_symbol(provider, InMemorySymbols(), RecordingPublisher())(
        FAKE, "XETR", "FAKE.DE"
    )

    assert provider.resolved == [(FAKE, "XETR", "FAKE.DE")]
    assert symbol.name == "Name at the provider"


async def test_a_non_eur_listing_is_refused_with_the_reason_and_nothing_is_stored():
    provider = FakeMarketDataProvider(listing(isin=USD_FAKE_ISIN, currency=USD))
    symbols, publisher = InMemorySymbols(), RecordingPublisher()

    with pytest.raises(NonEurListingError, match="Only EUR listings can be added"):
        await _add_symbol(provider, symbols, publisher)(ISIN(USD_FAKE_ISIN), "XETR", "FAKE.DE")

    assert symbols.stored == {}
    assert publisher.events == []


async def test_adding_the_same_listing_twice_is_refused():
    provider = FakeMarketDataProvider(listing())
    symbols, publisher = InMemorySymbols(), RecordingPublisher()
    add = _add_symbol(provider, symbols, publisher)
    await add(FAKE, "XETR", "FAKE.DE")

    with pytest.raises(SymbolAlreadyAddedError):
        await add(FAKE, "XETR", "FAKE.DE")

    assert len(symbols.stored) == 1
    assert len(publisher.events) == 1


async def test_the_same_isin_on_another_exchange_is_a_different_listing():
    provider = FakeMarketDataProvider(listing(), listing(exchange="XPAR", ticker="FAKE.PA"))
    symbols = InMemorySymbols()
    add = _add_symbol(provider, symbols, RecordingPublisher())

    await add(FAKE, "XETR", "FAKE.DE")
    await add(FAKE, "XPAR", "FAKE.PA")

    assert len(symbols.stored) == 2


async def test_a_provider_failure_stores_nothing():
    provider = FakeMarketDataProvider()
    symbols, publisher = InMemorySymbols(), RecordingPublisher()

    with pytest.raises(ProviderError):
        await _add_symbol(provider, symbols, publisher)(ISIN(OTHER_FAKE_ISIN), "XETR", "NOPE.DE")

    assert symbols.stored == {}
    assert publisher.events == []


class _MismatchingProvider(FakeMarketDataProvider):
    """Answers every resolve with a listing of another ISIN."""

    async def resolve(self, isin: ISIN, exchange: str, ticker: str) -> Listing:
        return listing(isin=OTHER_FAKE_ISIN)


async def test_a_listing_resolved_with_another_isin_is_refused_and_nothing_is_stored():
    symbols, publisher = InMemorySymbols(), RecordingPublisher()

    with pytest.raises(ListingMismatchError):
        await _add_symbol(_MismatchingProvider(), symbols, publisher)(FAKE, "XETR", "FAKE.DE")

    assert symbols.stored == {}
    assert publisher.events == []


async def test_removing_a_symbol_deletes_it_and_publishes_symbol_removed():
    provider = FakeMarketDataProvider(listing())
    symbols, publisher = InMemorySymbols(), RecordingPublisher()
    symbol = await _add_symbol(provider, symbols, publisher)(FAKE, "XETR", "FAKE.DE")
    publisher.events.clear()

    prices = InMemoryPrices()
    await prices.upsert(symbol.symbol_id, [PriceBar(date(2026, 11, 20), Decimal("10.0000"))])

    await RemoveSymbol(
        symbols,
        prices,
        InMemoryQuotes(),
        publisher,
        FixedClock(AT),
        SequentialIdGenerator(),
        FakeSymbolUsage(),
        NoSymbolLock(),
    )(symbol.symbol_id)

    assert symbols.stored == {}
    assert prices.rows == {}
    [event] = publisher.events
    assert isinstance(event, SymbolRemoved)
    assert event.symbol_id == UUID(int=1)


async def test_removing_a_symbol_with_transactions_is_refused_and_nothing_changes():
    provider = FakeMarketDataProvider(listing())
    symbols, publisher = InMemorySymbols(), RecordingPublisher()
    symbol = await _add_symbol(provider, symbols, publisher)(FAKE, "XETR", "FAKE.DE")
    publisher.events.clear()
    prices = InMemoryPrices()
    await prices.upsert(symbol.symbol_id, [PriceBar(date(2026, 11, 20), Decimal("10.0000"))])

    with pytest.raises(SymbolInUseError):
        await RemoveSymbol(
            symbols,
            prices,
            InMemoryQuotes(),
            publisher,
            FixedClock(AT),
            SequentialIdGenerator(),
            FakeSymbolUsage(symbol.symbol_id),
            NoSymbolLock(),
        )(symbol.symbol_id)

    assert list(symbols.stored) == [symbol.symbol_id]
    assert prices.rows != {}
    assert publisher.events == []


async def test_removing_an_unknown_symbol_is_refused_and_publishes_nothing():
    symbols, publisher = InMemorySymbols(), RecordingPublisher()

    with pytest.raises(SymbolNotFoundError):
        await RemoveSymbol(
            symbols,
            InMemoryPrices(),
            InMemoryQuotes(),
            publisher,
            FixedClock(AT),
            SequentialIdGenerator(),
            FakeSymbolUsage(),
            NoSymbolLock(),
        )(SymbolId(UUID(int=9)))

    assert publisher.events == []


class _Search:
    """`SearchSymbols` over the fake reader, with the Symbols that are already added."""

    def __init__(self, provider: FakeMarketDataProvider, *tracked: tuple[str, str, str, UUID]):
        self.symbols = InMemorySymbols()
        units = InMemorySymbolUnits(self.symbols)
        self.reader = units.reader
        self._tracked = tracked
        self._query = SearchSymbols(provider, InMemorySymbolReadUnits(units.reader))

    async def __call__(self, query: str) -> list[ListingView]:
        for isin, exchange, ticker, symbol_id in self._tracked:
            await self.symbols.add(
                Symbol(SymbolId(symbol_id), ISIN(isin), exchange, ticker, "Added", EUR)
            )
        return await self._query(query)


def _search_provider() -> FakeMarketDataProvider:
    return FakeMarketDataProvider(
        listing(),
        listing(exchange="XPAR", ticker="FAKE.PA", name="Fake World Fund (Paris)"),
        listing(isin=OTHER_FAKE_ISIN, ticker="OTHER.DE", name="Other Fake Fund"),
        listing(isin=USD_FAKE_ISIN, ticker="DOLLAR.US", currency=USD, name="Dollar Fund"),
    )


@pytest.mark.parametrize("query", ["World", "other.de", OTHER_FAKE_ISIN])
async def test_a_name_ticker_or_isin_query_returns_the_listing_fields(query: str):
    results = await _Search(_search_provider())(query)

    hit = next(r for r in results if r.isin == OTHER_FAKE_ISIN or "World" in r.name)
    assert hit.model_dump(exclude={"name", "isin", "exchange", "exchange_name", "ticker"}) == {
        "currency": "EUR",
        "can_add": True,
        "reason": None,
        "symbol_id": None,
    }
    assert hit.exchange_name in {"XETRA", "Euronext Paris"}
    assert (hit.exchange, hit.ticker) in {
        ("XETR", "FAKE.DE"),
        ("XPAR", "FAKE.PA"),
        ("XETR", "OTHER.DE"),
    }


async def test_a_non_eur_listing_cannot_be_added_and_says_why():
    [result] = await _Search(_search_provider())("Dollar")

    assert result.currency == "USD"
    assert result.can_add is False
    assert result.reason == "Only EUR listings can be added"
    assert result.symbol_id is None


async def test_an_already_added_listing_carries_its_symbol_id_and_cannot_be_added_again():
    known = SymbolId(UUID(int=7))
    search = _Search(_search_provider(), (OTHER_FAKE_ISIN, "XETR", "OTHER.DE", known.value))

    [result] = await search("Other")

    assert result.symbol_id == known.value
    assert result.can_add is False
    assert result.reason == "Already added"


async def test_one_isin_on_two_exchanges_is_two_results_and_one_lookup():
    search = _Search(_search_provider())

    results = await search("Fake World")

    assert sorted(r.exchange for r in results) == ["XETR", "XPAR"]
    assert {r.isin for r in results} == {FAKE_ISIN}
    assert search.reader.listing_lookups == 1


async def test_at_most_twenty_results_are_returned():
    many = [listing(ticker=f"T{n}.DE") for n in range(25)]
    provider = FakeMarketDataProvider(*many)

    results = await _Search(provider)("Fake")

    assert len(results) == 20


async def test_a_provider_failure_propagates_as_a_provider_error():
    provider = _search_provider()
    provider.search_error = ProviderUnavailableError("down")

    with pytest.raises(ProviderUnavailableError):
        await _Search(provider)("Fake")
