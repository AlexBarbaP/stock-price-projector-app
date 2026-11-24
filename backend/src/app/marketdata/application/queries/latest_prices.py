"""Query: the latest price and data age of many Symbols, one read for the batch."""

from collections.abc import Mapping, Sequence
from datetime import timedelta

from app.marketdata.application.api import LatestPrice
from app.marketdata.application.ports.outbound.price_reader import PriceReader
from app.marketdata.domain.latest_price import newest
from app.marketdata.domain.symbol import EUR
from app.shared_kernel.clock import Clock
from app.shared_kernel.symbol_id import SymbolId

_NO_AGE = timedelta(0)


class GetLatestPrices:
    def __init__(self, reader: PriceReader, clock: Clock) -> None:
        self._reader = reader
        self._clock = clock

    async def __call__(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, LatestPrice]:
        """A Symbol with no price is absent. Data age is the Clock's now minus the as-of time."""
        if not symbol_ids:
            return {}
        now = self._clock.now()
        latest: dict[SymbolId, LatestPrice] = {}
        # Only EUR listings can be added (the Symbol invariant), so every price is in EUR.
        for symbol_id, reading in (await self._reader.readings(symbol_ids)).items():
            found = newest(reading.quote, reading.close, EUR)
            if found is not None:
                age = max(now - found.as_of, _NO_AGE)
                latest[symbol_id] = LatestPrice(
                    symbol_id, found.price, found.as_of, found.source, age
                )
        return latest
