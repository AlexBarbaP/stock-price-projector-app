"""Command: edit one Transaction in its ledger; the whole dated sequence is re-checked."""

from dataclasses import dataclass, replace
from uuid import UUID

from app.portfolio.application.api import TransactionEdited, TransactionSnapshot
from app.portfolio.application.commands.record_transaction import (
    RecordTransactionCommand,
    build_transaction,
)
from app.portfolio.application.ports.outbound.ledgers import LedgerRepository
from app.portfolio.domain.errors import InvalidTransactionError, UnknownTransactionError
from app.portfolio.domain.transaction import Transaction
from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.ports.symbol_lock import SymbolLock
from app.shared_kernel.clock import Clock


@dataclass(frozen=True, slots=True)
class EditTransactionCommand:
    """The new values, including type and Symbol so a change of either can be refused
    clearly. Source and external reference are kept from the stored Transaction."""

    transaction_id: UUID
    values: RecordTransactionCommand


def refuse_changed_kind(before: Transaction, values: RecordTransactionCommand) -> None:
    """An edit keeps the type and the Symbol; the preview of an edit repeats this refusal."""
    if values.type is not before.type or values.symbol_id != before.symbol_id:
        raise InvalidTransactionError(
            "An edit cannot change the type or the Symbol; delete the transaction and add "
            "a new one instead."
        )


class EditTransaction:
    def __init__(
        self,
        ledgers: LedgerRepository,
        publisher: EventPublisher,
        clock: Clock,
        ids: IdGenerator,
        symbol_lock: SymbolLock,
    ) -> None:
        self._ledgers = ledgers
        self._publisher = publisher
        self._clock = clock
        self._ids = ids
        self._symbol_lock = symbol_lock

    async def __call__(self, command: EditTransactionCommand) -> Transaction:
        """Raises `UnknownTransactionError`, `InvalidTransactionError` (also for a changed type
        or Symbol), `NegativeHoldingError` or `ConcurrentChangeError`; a refused edit saves and
        publishes nothing."""
        ledger = await self._ledgers.find_by_transaction(command.transaction_id)
        if ledger is None:
            raise UnknownTransactionError(command.transaction_id)
        before = next(
            (tx for tx in ledger.transactions if tx.transaction_id == command.transaction_id),
            None,
        )
        if before is None:  # deleted between the lookup and the load
            raise UnknownTransactionError(command.transaction_id)
        if before.symbol_id is not None:
            await self._symbol_lock.acquire(before.symbol_id)
        values = command.values
        refuse_changed_kind(before, values)
        after = build_transaction(
            command.transaction_id,
            replace(values, source=before.source, external_reference=before.external_reference),
        )
        if after == before:  # nothing changed: no version bump, no event
            return before
        ledger.replace(command.transaction_id, after)
        await self._ledgers.save(ledger)
        await self._publisher.publish(
            TransactionEdited(
                event_id=self._ids.new_id(),
                occurred_at=self._clock.now(),
                before=TransactionSnapshot.of(before),
                after=TransactionSnapshot.of(after),
            )
        )
        return after
