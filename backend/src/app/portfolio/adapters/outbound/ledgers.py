"""SQLAlchemy `LedgerRepository` on the caller's session. Never commits."""

from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from sqlalchemy import (
    CursorResult,
    Table,
    bindparam,
    delete,
    func,
    insert,
    select,
    tuple_,
    update,
)
from sqlalchemy import (
    cast as sql_cast,
)
from sqlalchemy.dialects.postgresql import ARRAY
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
from app.shared_kernel.clock import Clock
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

    def __init__(self, session: AsyncSession, clock: Clock) -> None:
        self._session = session
        self._clock = clock
        self._loaded: dict[UUID, dict[UUID, Transaction]] = {}
        self._versions: dict[UUID, int] = {}

    async def get(self, symbol_id: SymbolId | None) -> SymbolLedger | AccountLedger:
        return (await self.get_many([symbol_id]))[symbol_id]

    async def get_many(
        self, symbol_ids: Sequence[SymbolId | None]
    ) -> Mapping[SymbolId | None, SymbolLedger | AccountLedger]:
        wanted = list(dict.fromkeys(symbol_ids))
        keys = [_key(s) for s in wanted]
        rows = (
            await self._session.execute(
                select(LedgerRow.ledger_key, LedgerRow.version, _TRANSACTIONS)
                .select_from(LedgerRow)
                .outerjoin(_TRANSACTIONS, _TRANSACTIONS.c.ledger_key == LedgerRow.ledger_key)
                .where(LedgerRow.ledger_key.in_(keys))
                .order_by(_TRANSACTIONS.c.recorded_seq)
            )
        ).all()
        versions: dict[UUID, int] = {}
        loaded: dict[UUID, list[Transaction]] = {key: [] for key in keys}
        for row in rows:
            versions[row.ledger_key] = row.version
            if row.id is not None:
                loaded[row.ledger_key].append(_transaction(row))
        found: dict[SymbolId | None, SymbolLedger | AccountLedger] = {}
        for symbol_id, key in zip(wanted, keys, strict=True):
            transactions, version = loaded[key], versions.get(key, 0)
            self._loaded[key] = {tx.transaction_id: tx for tx in transactions}
            self._versions[key] = version
            found[symbol_id] = (
                AccountLedger(transactions, version)
                if symbol_id is None
                else SymbolLedger(symbol_id, transactions, version)
            )
        return found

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
        await self.save_all([ledger])

    async def save_all(self, ledgers: Sequence[SymbolLedger | AccountLedger]) -> None:
        """A bounded number of statements however many ledgers: one version bump per kind
        (first save, later save), one delete, one insert, and an update per edited row."""
        await self._load_unseen(ledgers)
        changed: dict[UUID, dict[UUID, Transaction]] = {}
        for ledger in ledgers:
            key = _key(_symbol_of(ledger))
            current = {tx.transaction_id: tx for tx in ledger.transactions}
            if current != self._loaded[key]:  # nothing to write: no version bump either
                changed[key] = current
        if not changed:
            return
        # The stored versions, advanced by this instance's saves.
        await self._bump_versions({key: self._versions[key] for key in changed})
        try:
            await self._write_differences(changed)
        except IntegrityError as e:
            if _REFERENCE_INDEX in str(e.orig):
                raise DuplicateTransactionError from e
            raise
        for key, current in changed.items():
            self._loaded[key] = current
            self._versions[key] += 1

    async def _load_unseen(self, ledgers: Sequence[SymbolLedger | AccountLedger]) -> None:
        """Saving a ledger this instance did not load: read what is stored to diff against;
        the caller's loaded version decides staleness."""
        unseen = [ledger for ledger in ledgers if _key(_symbol_of(ledger)) not in self._loaded]
        if not unseen:
            return
        await self.get_many([_symbol_of(ledger) for ledger in unseen])
        for ledger in unseen:
            self._versions[_key(_symbol_of(ledger))] = ledger.version

    async def _write_differences(self, changed: dict[UUID, dict[UUID, Transaction]]) -> None:
        removed: list[UUID] = []
        added: list[dict[str, Any]] = []
        recorded_at = self._clock.now()
        for key, current in changed.items():
            loaded = self._loaded[key]
            removed.extend(tx_id for tx_id in loaded if tx_id not in current)
            for tx_id, tx in current.items():
                if tx_id not in loaded:
                    added.append(_values(tx, key) | {"recorded_at": recorded_at})
                elif loaded[tx_id] != tx:
                    await self._session.execute(
                        update(_TRANSACTIONS)
                        .where(_TRANSACTIONS.c.id == tx_id)
                        .values(**{k: v for k, v in _values(tx, key).items() if k != "id"})
                    )
        if removed:
            await self._session.execute(
                delete(_TRANSACTIONS).where(_TRANSACTIONS.c.id.in_(removed))
            )
        if added:
            await self._session.execute(_insert_rows(), _columns_of(added))

    async def _bump_versions(self, loaded_versions: dict[UUID, int]) -> None:
        """A first save inserts the ledger row (a racing first save inserts nothing); a later
        one updates it only from the loaded version. Any row missing means a lost race."""
        first = [key for key, version in loaded_versions.items() if version == 0]
        later = [(key, version) for key, version in loaded_versions.items() if version > 0]
        if first:
            result = await self._session.execute(
                pg_insert(LedgerRow)
                .values([{"ledger_key": key, "version": 1} for key in first])
                .on_conflict_do_nothing()
            )
            if cast("CursorResult[Any]", result).rowcount != len(first):
                raise ConcurrentChangeError
        if later:
            result = await self._session.execute(
                update(LedgerRow)
                .where(tuple_(LedgerRow.ledger_key, LedgerRow.version).in_(later))
                .values(version=LedgerRow.version + 1)
            )
            if cast("CursorResult[Any]", result).rowcount != len(later):
                raise ConcurrentChangeError


_INSERTED = (
    "id",
    "ledger_key",
    "type",
    "trade_date",
    "symbol_id",
    "quantity",
    "price",
    "amount",
    "fees",
    "source",
    "external_reference",
    "recorded_at",
)


def _insert_rows() -> Any:
    """One INSERT whatever the row count: each column travels as one array parameter, unnested
    in order (`WITH ORDINALITY`), so `recorded_seq` follows the list. A multi-row VALUES insert
    binds 12 parameters a row and breaks Postgres's 32,767-parameter limit above 2,730 rows."""
    arrays = [sql_cast(bindparam(name), ARRAY(_TRANSACTIONS.c[name].type)) for name in _INSERTED]
    rows = (
        func.unnest(*arrays)
        .table_valued(*_INSERTED, with_ordinality="position")
        .render_derived(name="new_rows")
    )
    return insert(_TRANSACTIONS).from_select(
        list(_INSERTED),
        select(*(rows.c[name] for name in _INSERTED)).order_by(rows.c.position),
    )


def _columns_of(added: Sequence[dict[str, Any]]) -> dict[str, list[Any]]:
    return {name: [row[name] for row in added] for name in _INSERTED}


def _symbol_of(ledger: SymbolLedger | AccountLedger) -> SymbolId | None:
    return ledger.symbol_id if isinstance(ledger, SymbolLedger) else None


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
