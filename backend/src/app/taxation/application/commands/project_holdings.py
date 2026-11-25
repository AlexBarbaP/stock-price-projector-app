"""Keep the holding movements in step with Portfolio's transaction events.

Each method is idempotent: the repository ignores an event no later than the one that last
touched the Transaction, so a redelivered event is a no-op. A Transaction that is not a buy or
sell still leaves a zero-share marker row, so a late, older trade event cannot insert a movement.
A buy or sell without a Symbol or quantity raises `InvalidTransactionEventError`, so the
delivery dead-letters instead of dropping it.
"""

from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.portfolio.application.api import (
    ImportedTransaction,
    TransactionDeleted,
    TransactionEdited,
    TransactionRecorded,
    TransactionsImported,
    TransactionSnapshot,
    TransactionType,
)
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.symbol_id import SymbolId
from app.taxation.application.ports.outbound.holding_movements import HoldingMovementRepository
from app.taxation.domain.holding_movement import HoldingMovement

NO_SYMBOL = SymbolId(UUID(int=0))
"""The Symbol of a marker row whose Transaction has none (a fee, say)."""


class InvalidTransactionEventError(InvalidValueError):
    """A buy or sell event carries no Symbol or no quantity."""


def _movement(
    transaction_id: UUID,
    type: TransactionType,
    symbol_id: UUID | None,
    trade_date: date,
    quantity: Decimal | None,
    event_id: UUID,
) -> HoldingMovement:
    """The movement of a buy or sell; a zero-share marker for anything else."""
    if type not in (TransactionType.BUY, TransactionType.SELL):
        symbol = NO_SYMBOL if symbol_id is None else SymbolId(symbol_id)
        return HoldingMovement(transaction_id, symbol, trade_date, Decimal(0), event_id)
    if symbol_id is None or quantity is None:
        raise InvalidTransactionEventError("A buy or sell needs a Symbol and a quantity.")
    signed = quantity if type is TransactionType.BUY else -quantity
    return HoldingMovement(transaction_id, SymbolId(symbol_id), trade_date, signed, event_id)


def _of_snapshot(snap: TransactionSnapshot, event_id: UUID) -> HoldingMovement:
    return _movement(
        snap.transaction_id, snap.type, snap.symbol_id, snap.trade_date, snap.quantity, event_id
    )


def _of_imported(tx: ImportedTransaction, event_id: UUID) -> HoldingMovement:
    return _movement(tx.transaction_id, tx.type, tx.symbol_id, tx.trade_date, tx.quantity, event_id)


class ProjectHoldings:
    def __init__(self, repository: HoldingMovementRepository) -> None:
        self._repository = repository

    async def on_recorded(self, event: TransactionRecorded) -> None:
        await self._repository.upsert([_of_snapshot(event.transaction, event.event_id)])

    async def on_edited(self, event: TransactionEdited) -> None:
        await self._repository.upsert([_of_snapshot(event.after, event.event_id)])

    async def on_deleted(self, event: TransactionDeleted) -> None:
        await self._repository.tombstone([_of_snapshot(event.transaction, event.event_id)])

    async def on_imported(self, events: Iterable[TransactionsImported]) -> None:
        movements = [
            _of_imported(tx, event.event_id) for event in events for tx in event.transactions
        ]
        if movements:
            await self._repository.upsert(movements)
