"""Outbound port: read-side projection of Transactions (queries never use the repository)."""

from datetime import date
from typing import Protocol
from uuid import UUID

from app.portfolio.application.queries.views import TransactionFilters, TransactionRow
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId


class TransactionReadModel(Protocol):
    async def list(
        self, filters: TransactionFilters, after: tuple[date, UUID] | None, limit: int
    ) -> list[TransactionRow]:
        """Newest first by (trade date, ID); only rows strictly after `after` in that order.
        One query. `symbol_name` and `ticker` come back `None`: the caller fills them."""
        ...

    async def all_ledger_rows(self) -> list[TransactionRow]:
        """Every Transaction of every ledger, in recording order, in one query (for holdings)."""
        ...

    async def cash_flows(self, period: DateRange | None) -> list[TransactionRow]:
        """Transactions with a trade date inside the inclusive period (all when `None`), by
        trade date then recording order, in one query."""
        ...

    async def ledger_rows(self, symbol_id: SymbolId) -> list[TransactionRow]:
        """One Symbol ledger's Transactions, in recording order, in one query."""
        ...
