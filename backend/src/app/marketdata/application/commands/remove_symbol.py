"""Command: remove a Symbol. Later tickets extend it to delete stored prices and the quote."""

from app.marketdata.application.api import SymbolRemoved
from app.marketdata.application.errors import SymbolNotFoundError
from app.marketdata.application.ports.outbound.symbols import SymbolRepository
from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.shared_kernel.symbol_id import SymbolId


class RemoveSymbol:
    def __init__(
        self, symbols: SymbolRepository, publisher: EventPublisher, clock: Clock, ids: IdGenerator
    ) -> None:
        self._symbols = symbols
        self._publisher = publisher
        self._clock = clock
        self._ids = ids

    async def __call__(self, symbol_id: SymbolId) -> None:
        if not await self._symbols.delete(symbol_id):
            raise SymbolNotFoundError
        await self._publisher.publish(
            SymbolRemoved(
                event_id=self._ids.new_id(),
                occurred_at=self._clock.now(),
                symbol_id=symbol_id.value,
            )
        )
