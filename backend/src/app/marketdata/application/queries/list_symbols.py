"""Query: a page of Symbols sorted by name, keyset-paginated on the name and Symbol ID."""

import base64
import binascii
import json
from dataclasses import dataclass
from typing import cast
from uuid import UUID

from app.marketdata.application.errors import InvalidCursorError
from app.marketdata.application.ports.outbound.symbol_reader import SymbolCursor, SymbolReader
from app.marketdata.application.queries.latest_prices import GetLatestPrices
from app.marketdata.application.queries.views import SymbolView, latest_price_view
from app.shared_kernel.symbol_id import SymbolId


def encode_cursor(view: SymbolView) -> str:
    payload = json.dumps({"n": view.name, "i": str(view.id)})
    return base64.urlsafe_b64encode(payload.encode()).decode()


def decode_cursor(cursor: str) -> SymbolCursor:
    try:
        payload: object = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
        if not isinstance(payload, dict):
            raise InvalidCursorError
        fields = cast("dict[str, object]", payload)
        name, symbol_id = fields.get("n"), fields.get("i")
        if not isinstance(name, str) or not isinstance(symbol_id, str) or "\x00" in name:
            raise InvalidCursorError
        return SymbolCursor(name, SymbolId(UUID(symbol_id)))
    except (binascii.Error, ValueError, KeyError, TypeError) as e:
        raise InvalidCursorError from e


@dataclass(frozen=True)
class SymbolPage:
    items: list[SymbolView]
    next_cursor: str | None


class ListSymbols:
    def __init__(self, reader: SymbolReader, latest: GetLatestPrices) -> None:
        self._reader = reader
        self._latest = latest

    async def __call__(self, *, cursor: str | None, limit: int) -> SymbolPage:
        after = None if cursor is None else decode_cursor(cursor)
        rows = await self._reader.page(after=after, limit=limit + 1)
        shown = rows[:limit]
        latest = await self._latest([SymbolId(row.id) for row in shown])
        items = [
            row.model_copy(update={"latest_price": latest_price_view(latest.get(SymbolId(row.id)))})
            for row in shown
        ]
        has_more = len(rows) > limit
        return SymbolPage(items, encode_cursor(items[-1]) if has_more else None)
