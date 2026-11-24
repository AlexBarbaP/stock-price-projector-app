"""SQLAlchemy `LedgerRepository` on the caller's session. Never commits."""

from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from sqlalchemy import CursorResult, Table, delete, insert, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.portfolio.adapters.outbound.tables import ACCOUNT_LEDGER_KEY, LedgerRow, TransactionTable
from app.portfolio.application.errors import ConcurrentChangeError, DuplicateTransactionError
from app.portfolio.domain.ledger import AccountLedger, SymbolLedger
from app.portfolio.domain.transaction import (
    EUR,
    Transaction,
    TransactionSource,
    TransactionType,
)
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId

_TRANSACTIONS = cast("Table", TransactionTable.__table__)
_REFERENCE_INDEX = "transaction_source_external_reference_key"


def _key(symbol_id: SymbolId | None) -> UUID:
    return ACCOUNT_LEDGER_KEY if symbol_id is None else symbol_id.value


def _money(amount: Decimal | None) -> Money | None:
    return None if amount is None else Money(amount, EUR)


def _values(tx: Transaction, key: UUID) -> dict[str, Any]:
    return {
        "id": tx.transaction_id,
        "ledger_key": key,
        "type": tx.type.value,
        "trade_date": tx.trade_date,
        "symbol_id": None if tx.symbol_id is None else tx.symbol_id.value,
        "quantity": tx.quantity,
        "price": None if tx.price is None else tx.price.amount,
        "amount": tx.amount.amount,
        "fees": tx.fees.amount,
        "source": tx.source.value,
        "external_reference": tx.external_reference,
    }


class SqlLedgerRepository:
    """Loads a ledger's rows with its version in one query; saves the difference from what it
    loaded under an optimistic version check. One instance serves one transaction."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._loaded: dict[UUID, dict[UUID, Transaction]] = {}
        self._versions: dict[UUID, int] = {}

    async def get(self, symbol_id: SymbolId | None) -> SymbolLedger | AccountLedger:
        key = _key(symbol_id)
        rows = (
            await self._session.execute(
                select(LedgerRow.version, _TRANSACTIONS)
                .select_from(LedgerRow)
                .outerjoin(_TRANSACTIONS, _TRANSACTIONS.c.ledger_key == LedgerRow.ledger_key)
                .where(LedgerRow.ledger_key == key)
                .order_by(_TRANSACTIONS.c.recorded_seq)
            )
        ).all()
        version = rows[0].version if rows else 0
        transactions = [_transaction(row) for row in rows if row.id is not None]
        self._loaded[key] = {tx.transaction_id: tx for tx in transactions}
        self._versions[key] = version
        if symbol_id is None:
            return AccountLedger(transactions, version)
        return SymbolLedger(symbol_id, transactions, version)

    async def find_by_transaction(
        self, transaction_id: UUID
    ) -> SymbolLedger | AccountLedger | None:
        key = await self._session.scalar(
            select(_TRANSACTIONS.c.ledger_key).where(_TRANSACTIONS.c.id == transaction_id)
        )
        if key is None:
            return None
        return await self.get(None if key == ACCOUNT_LEDGER_KEY else SymbolId(key))

    async def save(self, ledger: SymbolLedger | AccountLedger) -> None:
        symbol_id = ledger.symbol_id if isinstance(ledger, SymbolLedger) else None
        key = _key(symbol_id)
        if key not in self._loaded:
            # Saving a ledger this instance did not load: read what is stored to diff against.
            await self.get(symbol_id)
            self._versions[key] = ledger.version  # the caller's loaded version decides staleness
        loaded = self._loaded[key]
        current = {tx.transaction_id: tx for tx in ledger.transactions}
        if current == loaded:  # nothing to write: no version bump either
            return
        version = self._versions[key]  # the stored version, advanced by this instance's saves
        await self._bump_version(key, version)
        try:
            await self._write_difference(key, loaded, current)
        except IntegrityError as e:
            if _REFERENCE_INDEX in str(e.orig):
                raise DuplicateTransactionError from e
            raise
        self._loaded[key] = current
        self._versions[key] = version + 1

    async def _write_difference(
        self, key: UUID, loaded: dict[UUID, Transaction], current: dict[UUID, Transaction]
    ) -> None:
        removed = [tx_id for tx_id in loaded if tx_id not in current]
        if removed:
            await self._session.execute(
                delete(_TRANSACTIONS).where(_TRANSACTIONS.c.id.in_(removed))
            )
        for tx_id, tx in current.items():
            if tx_id in loaded and loaded[tx_id] != tx:
                await self._session.execute(
                    update(_TRANSACTIONS)
                    .where(_TRANSACTIONS.c.id == tx_id)
                    .values(**{k: v for k, v in _values(tx, key).items() if k != "id"})
                )
        added = [_values(tx, key) for tx_id, tx in current.items() if tx_id not in loaded]
        if added:
            await self._session.execute(insert(_TRANSACTIONS).values(added))

    async def _bump_version(self, key: UUID, loaded_version: int) -> None:
        """A first save inserts the ledger row (a racing first save inserts nothing); a later
        one updates it only from the loaded version. Either way no row means a lost race."""
        if loaded_version == 0:
            result = await self._session.execute(
                pg_insert(LedgerRow).values(ledger_key=key, version=1).on_conflict_do_nothing()
            )
        else:
            result = await self._session.execute(
                update(LedgerRow)
                .where(LedgerRow.ledger_key == key, LedgerRow.version == loaded_version)
                .values(version=loaded_version + 1)
            )
        if cast("CursorResult[Any]", result).rowcount == 0:
            raise ConcurrentChangeError


def _transaction(row: Any) -> Transaction:
    return Transaction(
        transaction_id=row.id,
        type=TransactionType(row.type),
        trade_date=row.trade_date,
        symbol_id=None if row.symbol_id is None else SymbolId(row.symbol_id),
        quantity=row.quantity,
        price=_money(row.price),
        amount=Money(row.amount, EUR),
        fees=Money(row.fees, EUR),
        source=TransactionSource(row.source),
        external_reference=row.external_reference,
    )
