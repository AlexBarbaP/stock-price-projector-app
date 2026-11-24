"""Command-side check without a write: what `RecordTransaction` would store, saving nothing."""

from uuid import UUID

from app.portfolio.application.commands.edit_transaction import refuse_changed_kind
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
        # An edit does not check the catalog (a changed Symbol is refused first), so neither does
        # its preview.
        if replaces is None and command.symbol_id is not None:
            tracked = await self._catalog.summaries([command.symbol_id])
            if command.symbol_id not in tracked:
                raise SymbolNotTrackedError
        if replaces is None:
            ledger = await self._ledgers.get(command.symbol_id)
            tx = build_transaction(self._ids.new_id(), command)
            ledger.record(tx)
            return tx
        # Found by the Transaction, not by the new Symbol, so a changed Symbol is refused as the
        # edit refuses it.
        ledger = await self._ledgers.find_by_transaction(replaces)
        before = None
        if ledger is not None:
            before = next((t for t in ledger.transactions if t.transaction_id == replaces), None)
        if ledger is None or before is None:
            raise UnknownTransactionError(replaces)
        refuse_changed_kind(before, command)
        tx = build_transaction(replaces, command)
        ledger.replace(replaces, tx)
        return tx
