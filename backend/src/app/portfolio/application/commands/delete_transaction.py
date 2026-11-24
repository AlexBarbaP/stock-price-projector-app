"""Command: delete one Transaction from its ledger; the whole dated sequence is re-checked."""

from uuid import UUID

from app.portfolio.application.api import TransactionDeleted, TransactionSnapshot
from app.portfolio.application.ports.outbound.ledgers import LedgerRepository
from app.portfolio.domain.errors import UnknownTransactionError
from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock


class DeleteTransaction:
    def __init__(
        self, ledgers: LedgerRepository, publisher: EventPublisher, clock: Clock, ids: IdGenerator
    ) -> None:
        self._ledgers = ledgers
        self._publisher = publisher
        self._clock = clock
        self._ids = ids

    async def __call__(self, transaction_id: UUID) -> None:
        """Raises `UnknownTransactionError`, `NegativeHoldingError` (a later sell needs the
        shares) or `ConcurrentChangeError`; a refused delete saves and publishes nothing."""
        ledger = await self._ledgers.find_by_transaction(transaction_id)
        if ledger is None:
            raise UnknownTransactionError(transaction_id)
        removed = next(
            (tx for tx in ledger.transactions if tx.transaction_id == transaction_id), None
        )
        if removed is None:  # deleted between the lookup and the load
            raise UnknownTransactionError(transaction_id)
        ledger.remove(transaction_id)
        await self._ledgers.save(ledger)
        await self._publisher.publish(
            TransactionDeleted(
                event_id=self._ids.new_id(),
                occurred_at=self._clock.now(),
                transaction=TransactionSnapshot.of(removed),
            )
        )
