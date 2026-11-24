"""Command-side check without a write: what `RecordTransaction` would store, saving nothing."""

from uuid import UUID

from app.portfolio.application.commands.record_transaction import (
    RecordTransactionCommand,
    build_transaction,
)
from app.portfolio.application.errors import SymbolNotTrackedError
from app.portfolio.application.ports.outbound.ledgers import LedgerRepository
from app.portfolio.application.ports.outbound.symbol_catalog import SymbolCatalog
from app.portfolio.domain.errors import UnknownTransactionError
from app.portfolio.domain.transaction import Transaction
from app.ports.ids import IdGenerator


class PreviewTransaction:
    def __init__(self, ledgers: LedgerRepository, catalog: SymbolCatalog, ids: IdGenerator) -> None:
        self._ledgers = ledgers
        self._catalog = catalog
        self._ids = ids

    async def __call__(
        self, command: RecordTransactionCommand, replaces: UUID | None = None
    ) -> Transaction:
        """Same checks and the same `build_transaction` as record (or, with `replaces`, as the
        edit of that Transaction), so the amount cannot differ. Raises what they raise, except
        `ConcurrentChangeError`; nothing is saved or published."""
        if command.symbol_id is not None:
            tracked = await self._catalog.summaries([command.symbol_id])
            if command.symbol_id not in tracked:
                raise SymbolNotTrackedError
        ledger = await self._ledgers.get(command.symbol_id)
        if replaces is None:
            tx = build_transaction(self._ids.new_id(), command)
            ledger.record(tx)
            return tx
        tx = build_transaction(replaces, command)
        if not any(t.transaction_id == replaces for t in ledger.transactions):
            raise UnknownTransactionError(replaces)
        ledger.replace(replaces, tx)
        return tx
