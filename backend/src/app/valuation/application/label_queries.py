"""Queries over the label board: every current label, and a keyset page of them with names.

Only added Symbols count (a removed Symbol's entry stays on the board but is never shown).
"""

from __future__ import annotations

import base64
import binascii
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.errors import InvalidCursorError
from app.valuation.application.ports.outbound.label_board_repository import LabelBoardReader
from app.valuation.application.ports.outbound.symbol_catalog import SymbolCatalog
from app.valuation.application.results import SymbolLabelView


@dataclass(frozen=True, slots=True)
class NamedLabel:
    label: SymbolLabelView
    name: str


@dataclass(frozen=True, slots=True)
class LabelPage:
    items: list[NamedLabel]
    next_cursor: str | None


def encode_cursor(symbol_id: SymbolId) -> str:
    return base64.urlsafe_b64encode(str(symbol_id.value).encode()).decode()


def decode_cursor(cursor: str) -> SymbolId:
    try:
        return SymbolId(UUID(base64.urlsafe_b64decode(cursor.encode()).decode()))
    except (binascii.Error, ValueError) as e:
        raise InvalidCursorError from e


class CurrentLabels:
    def __init__(self, board: LabelBoardReader, catalog: SymbolCatalog) -> None:
        self._board = board
        self._catalog = catalog

    async def __call__(self) -> Sequence[SymbolLabelView]:
        return await self._board.read(
            await self._catalog.added_symbol_ids(), after=None, limit=None
        )


class ListLabels:
    def __init__(self, board: LabelBoardReader, catalog: SymbolCatalog) -> None:
        self._board = board
        self._catalog = catalog

    async def __call__(self, *, cursor: str | None, limit: int) -> LabelPage:
        after = None if cursor is None else decode_cursor(cursor)
        rows = await self._board.read(
            await self._catalog.added_symbol_ids(), after=after, limit=limit + 1
        )
        page = rows[:limit]
        names = await self._catalog.names([r.symbol_id for r in page])
        items = [NamedLabel(r, names[r.symbol_id]) for r in page if r.symbol_id in names]
        return LabelPage(items, encode_cursor(page[-1].symbol_id) if len(rows) > limit else None)
