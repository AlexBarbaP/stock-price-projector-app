"""Outbound port: read-side projection of Transactions (queries never use the repository)."""

from datetime import date
from typing import Protocol
from uuid import UUID

from app.portfolio.application.queries.views import TransactionFilters, TransactionRow


class TransactionReadModel(Protocol):
    async def list(
        self, filters: TransactionFilters, after: tuple[date, UUID] | None, limit: int
    ) -> list[TransactionRow]:
        """Newest first by (trade date, ID); only rows strictly after `after` in that order.
        One query. `symbol_name` and `ticker` come back `None`: the caller fills them."""
        ...
