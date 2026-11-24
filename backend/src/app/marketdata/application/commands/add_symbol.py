"""Command: add a Symbol. Re-resolves the listing at the provider, then stores it."""

from app.marketdata.application.api import SymbolAdded
from app.marketdata.application.errors import ListingMismatchError, SymbolAlreadyAddedError
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.application.ports.outbound.symbols import SymbolRepository
from app.marketdata.domain.symbol import Symbol
from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId


class AddSymbol:
    def __init__(
        self,
        provider: MarketDataProvider,
        symbols: SymbolRepository,
        publisher: EventPublisher,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._provider = provider
        self._symbols = symbols
        self._publisher = publisher
        self._clock = clock
        self._ids = ids

    async def __call__(self, isin: ISIN, exchange: str, ticker: str) -> Symbol:
        if await self._symbols.listing_exists(isin, exchange, ticker):
            raise SymbolAlreadyAddedError
        listing = await self._provider.resolve(isin, exchange, ticker)
        if listing.isin != isin:
            raise ListingMismatchError("The provider returned a different listing.")
        symbol = Symbol(
            SymbolId(self._ids.new_id()),
            listing.isin,
            listing.exchange,
            listing.ticker,
            listing.name,
            listing.currency,
        )
        await self._symbols.add(symbol)
        await self._publisher.publish(
            SymbolAdded(
                event_id=self._ids.new_id(),
                occurred_at=self._clock.now(),
                symbol_id=symbol.symbol_id.value,
                isin=symbol.isin.value,
                exchange=symbol.exchange,
                ticker=symbol.ticker,
            )
        )
        return symbol
