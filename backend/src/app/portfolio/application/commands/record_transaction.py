"""Command: record one Transaction in its ledger (the write path of spec 04)."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from app.portfolio.application.api import TransactionRecorded, TransactionSnapshot
from app.portfolio.application.errors import SymbolNotTrackedError
from app.portfolio.application.ports.outbound.ledgers import LedgerRepository
from app.portfolio.application.ports.outbound.symbol_catalog import SymbolCatalog
from app.portfolio.domain.errors import InvalidTransactionError
from app.portfolio.domain.transaction import (
    EUR,
    Transaction,
    TransactionSource,
    TransactionType,
)
from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.ports.symbol_lock import SymbolLock
from app.shared_kernel.clock import Clock
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money, round_price, round_quantity
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class RecordTransactionCommand:
    """Raw values as entered; `RecordTransaction` rounds them (ADR 0004) before the domain."""

    type: TransactionType
    trade_date: date
    symbol_id: SymbolId | None
    quantity: Decimal | None = None
    price: Decimal | None = None
    amount: Decimal | None = None
    fees: Decimal = Decimal(0)
    source: TransactionSource = TransactionSource.MANUAL
    external_reference: str | None = None


class RecordTransaction:
    def __init__(
        self,
        ledgers: LedgerRepository,
        catalog: SymbolCatalog,
        publisher: EventPublisher,
        clock: Clock,
        ids: IdGenerator,
        symbol_lock: SymbolLock,
    ) -> None:
        self._ledgers = ledgers
        self._catalog = catalog
        self._publisher = publisher
        self._clock = clock
        self._ids = ids
        self._symbol_lock = symbol_lock

    async def __call__(self, command: RecordTransactionCommand) -> Transaction:
        """Raises `SymbolNotTrackedError`, `InvalidTransactionError`, `NegativeHoldingError`
        or `ConcurrentChangeError`; a refused command saves and publishes nothing."""
        if command.symbol_id is not None:
            # Before the tracked check: a removal of the Symbol waits for this transaction.
            await self._symbol_lock.acquire(command.symbol_id)
            tracked = await self._catalog.summaries([command.symbol_id])
            if command.symbol_id not in tracked:
                raise SymbolNotTrackedError
        tx = self._transaction(command)
        ledger = await self._ledgers.get(command.symbol_id)
        ledger.record(tx)
        await self._ledgers.save(ledger)
        await self._publisher.publish(
            TransactionRecorded(
                event_id=self._ids.new_id(),
                occurred_at=self._clock.now(),
                transaction=TransactionSnapshot.of(tx),
            )
        )
        return tx

    def _transaction(self, command: RecordTransactionCommand) -> Transaction:
        return build_transaction(self._ids.new_id(), command)


def build_transaction(transaction_id: UUID, command: RecordTransactionCommand) -> Transaction:
    """Round the raw values (ADR 0004) and build the Transaction; shared with the edit."""
    fees = Money(round_money(command.fees), EUR)
    if command.type in (TransactionType.BUY, TransactionType.SELL):
        if command.symbol_id is None or command.quantity is None or command.price is None:
            raise InvalidTransactionError(
                f"A {command.type} needs a Symbol, a quantity and a price."
            )
        return Transaction.trade(
            transaction_id=transaction_id,
            type=command.type,
            trade_date=command.trade_date,
            symbol_id=command.symbol_id,
            quantity=round_quantity(command.quantity),
            price=Money(round_price(command.price), EUR),
            fees=fees,
            source=command.source,
            external_reference=command.external_reference,
        )
    if command.amount is None:
        raise InvalidTransactionError(f"A {command.type} needs an amount.")
    return Transaction(
        transaction_id=transaction_id,
        type=command.type,
        trade_date=command.trade_date,
        symbol_id=command.symbol_id,
        quantity=None,
        price=None,
        amount=Money(round_money(command.amount), EUR),
        fees=fees,
        source=command.source,
        external_reference=command.external_reference,
    )
