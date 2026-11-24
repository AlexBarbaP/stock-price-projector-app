"""Command: remove a Symbol with its stored prices and quote."""

from app.marketdata.application.api import SymbolRemoved
from app.marketdata.application.errors import SymbolInUseError, SymbolNotFoundError
from app.marketdata.application.ports.outbound.price_store import PriceStore
from app.marketdata.application.ports.outbound.quote_store import QuoteStore
from app.marketdata.application.ports.outbound.symbol_usage import SymbolUsage
from app.marketdata.application.ports.outbound.symbols import SymbolRepository
from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.ports.symbol_lock import SymbolLock
from app.shared_kernel.clock import Clock
from app.shared_kernel.symbol_id import SymbolId


class RemoveSymbol:
    def __init__(
        self,
        symbols: SymbolRepository,
        prices: PriceStore,
        quotes: QuoteStore,
        publisher: EventPublisher,
        clock: Clock,
        ids: IdGenerator,
        usage: SymbolUsage,
        symbol_lock: SymbolLock,
    ) -> None:
        self._symbol_lock = symbol_lock
        self._usage = usage
        self._symbols = symbols
        self._prices = prices
        self._quotes = quotes
        self._publisher = publisher
        self._clock = clock
        self._ids = ids

    async def __call__(self, symbol_id: SymbolId) -> None:
        """Raises `SymbolInUseError` (Transactions reference it), `SymbolNotFoundError`."""
        # Transactions being recorded for the Symbol commit first, so the check sees them.
        await self._symbol_lock.acquire(symbol_id)
        if await self._usage.in_use(symbol_id):
            raise SymbolInUseError
        if not await self._symbols.delete(symbol_id):
            raise SymbolNotFoundError
        await self._prices.delete_all(symbol_id)
        await self._quotes.delete(symbol_id)
        await self._publisher.publish(
            SymbolRemoved(
                event_id=self._ids.new_id(),
                occurred_at=self._clock.now(),
                symbol_id=symbol_id.value,
            )
        )
