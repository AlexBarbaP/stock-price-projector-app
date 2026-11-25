"""Outbound port: the store of ledger aggregates (commands load them through it)."""

from collections.abc import Mapping, Sequence
from typing import Protocol
from uuid import UUID

from app.portfolio.domain.ledger import AccountLedger, SymbolLedger
from app.shared_kernel.symbol_id import SymbolId


class LedgerRepository(Protocol):
    async def get(self, symbol_id: SymbolId | None) -> SymbolLedger | AccountLedger:
        """One ledger with all its Transactions in one query; `None` is the account ledger.
        A ledger never saved comes back empty at version 0."""
        ...

    async def get_many(
        self, symbol_ids: Sequence[SymbolId | None]
    ) -> Mapping[SymbolId | None, SymbolLedger | AccountLedger]:
        """Several ledgers, loaded like `get`, in one query; every requested key is present."""
        ...

    async def find_by_transaction(
        self, transaction_id: UUID
    ) -> SymbolLedger | AccountLedger | None:
        """The ledger holding this Transaction, loaded like `get`; `None` if no ledger does."""
        ...

    async def save(self, ledger: SymbolLedger | AccountLedger) -> None:
        """Write the ledger's Transactions and bump its version, only if the stored version is
        still the one loaded. Raises `ConcurrentChangeError` otherwise."""
        ...

    async def save_all(self, ledgers: Sequence[SymbolLedger | AccountLedger]) -> None:
        """Save several ledgers like `save`, with a constant number of statements. Raises
        `ConcurrentChangeError` if any stored version moved since it was loaded."""
        ...
