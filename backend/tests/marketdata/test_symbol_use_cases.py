"""AddSymbol and RemoveSymbol against in-memory fakes (use-case seam)."""

from datetime import UTC, datetime
from uuid import UUID

import pytest

from app.marketdata.application.api import SymbolAdded, SymbolRemoved
from app.marketdata.application.commands.add_symbol import AddSymbol
from app.marketdata.application.commands.remove_symbol import RemoveSymbol
from app.marketdata.application.errors import (
    ListingMismatchError,
    ProviderError,
    SymbolAlreadyAddedError,
    SymbolNotFoundError,
)
from app.marketdata.domain.errors import NonEurListingError
from app.marketdata.domain.listing import Listing
from app.marketdata.domain.symbol import BackfillState
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.marketdata.fakes import (
    FAKE_ISIN,
    OTHER_FAKE_ISIN,
    USD,
    USD_FAKE_ISIN,
    FakeMarketDataProvider,
    InMemorySymbols,
    RecordingPublisher,
    listing,
)

AT = datetime(2026, 11, 24, 9, 30, tzinfo=UTC)
FAKE = ISIN(FAKE_ISIN)


def _add_symbol(
    provider: FakeMarketDataProvider, symbols: InMemorySymbols, publisher: RecordingPublisher
) -> AddSymbol:
    return AddSymbol(provider, symbols, publisher, FixedClock(AT), SequentialIdGenerator())


async def test_adding_a_listing_stores_a_pending_symbol_and_publishes_symbol_added():
    provider = FakeMarketDataProvider(listing())
    symbols, publisher = InMemorySymbols(), RecordingPublisher()

    symbol = await _add_symbol(provider, symbols, publisher)(FAKE, "XETR", "FAKE.DE")

    assert symbol.symbol_id == SymbolId(UUID(int=1))
    assert (symbol.isin, symbol.exchange, symbol.ticker) == (FAKE, "XETR", "FAKE.DE")
    assert symbol.name == "Fake World Fund"
    assert symbol.backfill_state is BackfillState.PENDING
    assert symbol.first_trading_date is None
    assert symbols.stored == {symbol.symbol_id: symbol}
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

    await RemoveSymbol(symbols, publisher, FixedClock(AT), SequentialIdGenerator())(
        symbol.symbol_id
    )

    assert symbols.stored == {}
    [event] = publisher.events
    assert isinstance(event, SymbolRemoved)
    assert event.symbol_id == UUID(int=1)


async def test_removing_an_unknown_symbol_is_refused_and_publishes_nothing():
    symbols, publisher = InMemorySymbols(), RecordingPublisher()

    with pytest.raises(SymbolNotFoundError):
        await RemoveSymbol(symbols, publisher, FixedClock(AT), SequentialIdGenerator())(
            SymbolId(UUID(int=9))
        )

    assert publisher.events == []
