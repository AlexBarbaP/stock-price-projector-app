"""Query: a page of Transactions, newest first, keyset-paginated on (trade date, ID)."""

import base64
import binascii
from collections.abc import Mapping
from dataclasses import replace
from datetime import date
from uuid import UUID

from app.marketdata.application.api import SymbolSummary
from app.portfolio.application.errors import InvalidCursorError
from app.portfolio.application.ports.outbound.symbol_catalog import SymbolCatalog
from app.portfolio.application.ports.outbound.transaction_read_model import TransactionReadModel
from app.portfolio.application.queries.views import (
    TransactionFilters,
    TransactionPage,
    TransactionRow,
)
from app.shared_kernel.symbol_id import SymbolId


def encode_cursor(row: TransactionRow) -> str:
    return base64.urlsafe_b64encode(f"{row.trade_date.isoformat()}|{row.id}".encode()).decode()


def decode_cursor(cursor: str) -> tuple[date, UUID]:
    try:
        raw = base64.urlsafe_b64decode(cursor.encode()).decode()
        trade_date, sep, id_ = raw.partition("|")
        if not sep:
            raise ValueError("The cursor has no separator.")
        return date.fromisoformat(trade_date), UUID(id_)
    except (binascii.Error, ValueError) as e:
        raise InvalidCursorError from e


class ListTransactions:
    def __init__(self, reader: TransactionReadModel, catalog: SymbolCatalog) -> None:
        self._reader = reader
        self._catalog = catalog

    async def __call__(
        self, filters: TransactionFilters, *, cursor: str | None, limit: int
    ) -> TransactionPage:
        """Raises `InvalidCursorError`. Two queries a page: the rows, then every Symbol's name."""
        after = None if cursor is None else decode_cursor(cursor)
        rows = await self._reader.list(filters, after, limit + 1)
        items = rows[:limit]
        next_cursor = encode_cursor(items[-1]) if len(rows) > limit else None
        symbol_ids = sorted(
            {SymbolId(r.symbol_id) for r in items if r.symbol_id is not None}, key=str
        )
        summaries: Mapping[SymbolId, SymbolSummary] = {}
        if symbol_ids:
            summaries = await self._catalog.summaries(symbol_ids)
        named: list[TransactionRow] = []
        for row in items:
            summary = None if row.symbol_id is None else summaries.get(SymbolId(row.symbol_id))
            named.append(
                row
                if summary is None
                else replace(row, symbol_name=summary.name, ticker=summary.ticker)
            )
        return TransactionPage(named, next_cursor)
