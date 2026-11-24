"""Query: a Symbol's price series over a range, as two parallel arrays."""

from datetime import date

from app.marketdata.application.errors import SymbolNotFoundError
from app.marketdata.application.ports.outbound.price_store import PriceStore
from app.marketdata.application.ports.outbound.symbol_reader import SymbolReader
from app.marketdata.application.queries.views import PriceSeriesView
from app.shared_kernel.clock import Clock
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId


class GetPriceSeries:
    def __init__(self, reader: SymbolReader, prices: PriceStore, clock: Clock) -> None:
        self._reader = reader
        self._prices = prices
        self._clock = clock

    async def __call__(
        self, symbol_id: SymbolId, start: date | None = None, end: date | None = None
    ) -> PriceSeriesView:
        """The range is clamped to the Symbol's first trading date and today. A Symbol with no
        history yet (or a range outside the clamp) gives empty arrays."""
        view = await self._reader.get(symbol_id)
        if view is None:
            raise SymbolNotFoundError
        first = view.first_trading_date
        if first is None:
            return PriceSeriesView(dates=[], closes=[])
        low = first if start is None else max(start, first)
        today = self._clock.today()
        high = today if end is None else min(end, today)
        if low > high:
            return PriceSeriesView(dates=[], closes=[])
        bars = (await self._prices.series([symbol_id], DateRange(low, high))).get(symbol_id, [])
        return PriceSeriesView(
            dates=[bar.day for bar in bars], closes=[bar.adjusted_close for bar in bars]
        )
