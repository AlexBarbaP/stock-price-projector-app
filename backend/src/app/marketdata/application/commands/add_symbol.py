"""Command: add a Symbol. Re-resolves the listing at the provider, then stores it."""

from app.marketdata.application.api import SymbolAdded
from app.marketdata.application.errors import ListingMismatchError, SymbolAlreadyAddedError
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.application.ports.outbound.symbol_units import SymbolUnits
from app.marketdata.domain.symbol import Symbol
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId


class AddSymbol:
    def __init__(
        self,
        provider: MarketDataProvider,
        units: SymbolUnits,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._provider = provider
        self._units = units
        self._clock = clock
        self._ids = ids

    async def __call__(self, isin: ISIN, exchange: str, ticker: str) -> Symbol:
        """The provider is asked between two transactions (ADR 0027): the duplicate check first,
        so an added listing costs no provider call, then the write, which checks again."""
        async with self._units.begin() as scope:
            if await scope.symbols.listing_exists(isin, exchange, ticker):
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
            first_trading_date=listing.first_trading_date,
        )
        async with self._units.begin() as scope:
            # Another request may have added it while the provider answered.
            if await scope.symbols.listing_exists(isin, exchange, ticker):
                raise SymbolAlreadyAddedError
            await scope.symbols.add(symbol)
            await scope.publisher.publish(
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
