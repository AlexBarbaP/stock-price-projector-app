"""Keep the holding movements in step with Portfolio's transaction events.

Each method is idempotent: the repository ignores an event no later than the one that last
touched the Transaction, so a redelivered event is a no-op.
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
from app.shared_kernel.symbol_id import SymbolId
from app.taxation.application.ports.outbound.holding_movements import HoldingMovementRepository
from app.taxation.domain.holding_movement import HoldingMovement


def _movement(
    transaction_id: UUID,
    type: TransactionType,
    symbol_id: UUID | None,
    trade_date: date,
    quantity: Decimal | None,
    event_id: UUID,
) -> HoldingMovement | None:
    """The movement of a buy or sell; None for anything else."""
    if type not in (TransactionType.BUY, TransactionType.SELL):
        return None
    if symbol_id is None or quantity is None:
        return None
    signed = quantity if type is TransactionType.BUY else -quantity
    return HoldingMovement(transaction_id, SymbolId(symbol_id), trade_date, signed, event_id)


def _of_snapshot(snap: TransactionSnapshot, event_id: UUID) -> HoldingMovement | None:
    return _movement(
        snap.transaction_id, snap.type, snap.symbol_id, snap.trade_date, snap.quantity, event_id
    )


def _of_imported(tx: ImportedTransaction, event_id: UUID) -> HoldingMovement | None:
    return _movement(tx.transaction_id, tx.type, tx.symbol_id, tx.trade_date, tx.quantity, event_id)


def _present(movements: Iterable[HoldingMovement | None]) -> list[HoldingMovement]:
    return [m for m in movements if m is not None]


class ProjectHoldings:
    def __init__(self, repository: HoldingMovementRepository) -> None:
        self._repository = repository

    async def on_recorded(self, event: TransactionRecorded) -> None:
        if (movement := _of_snapshot(event.transaction, event.event_id)) is not None:
            await self._repository.upsert([movement])

    async def on_edited(self, event: TransactionEdited) -> None:
        if (movement := _of_snapshot(event.after, event.event_id)) is not None:
            await self._repository.upsert([movement])
        else:
            await self._repository.clear(event.after.transaction_id, event.event_id)

    async def on_deleted(self, event: TransactionDeleted) -> None:
        if (movement := _of_snapshot(event.transaction, event.event_id)) is not None:
            await self._repository.tombstone([movement])

    async def on_imported(self, events: Iterable[TransactionsImported]) -> None:
        movements = _present(
            _of_imported(tx, event.event_id) for event in events for tx in event.transactions
        )
        if movements:
            await self._repository.upsert(movements)
