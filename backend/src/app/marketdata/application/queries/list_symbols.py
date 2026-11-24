"""Query: a page of Symbols in insertion order, keyset-paginated on the Symbol ID."""

import base64
import binascii
from dataclasses import dataclass
from uuid import UUID

from app.marketdata.application.errors import InvalidCursorError
from app.marketdata.application.ports.outbound.symbol_reader import SymbolReader
from app.marketdata.application.queries.views import SymbolView
from app.shared_kernel.symbol_id import SymbolId


def encode_cursor(view: SymbolView) -> str:
    return base64.urlsafe_b64encode(str(view.id).encode()).decode()


def decode_cursor(cursor: str) -> SymbolId:
    try:
        return SymbolId(UUID(base64.urlsafe_b64decode(cursor.encode()).decode()))
    except (binascii.Error, ValueError) as e:
        raise InvalidCursorError from e


@dataclass(frozen=True)
class SymbolPage:
    items: list[SymbolView]
    next_cursor: str | None


class ListSymbols:
    def __init__(self, reader: SymbolReader) -> None:
        self._reader = reader

    async def __call__(self, *, cursor: str | None, limit: int) -> SymbolPage:
        after = None if cursor is None else decode_cursor(cursor)
        rows = await self._reader.page(after=after, limit=limit + 1)
        items = rows[:limit]
        has_more = len(rows) > limit
        return SymbolPage(items, encode_cursor(items[-1]) if has_more else None)
