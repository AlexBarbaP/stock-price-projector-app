"""SQLAlchemy `LabelBoardRepository` and `LabelBoardReader` on the caller's session."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.adapters.outbound.tables import LabelAnnouncementRow, LabelBoardRow
from app.valuation.application.results import SymbolLabelView
from app.valuation.domain.analysis_period import PeriodPreset
from app.valuation.domain.label_announcement import AnnouncedLabel
from app.valuation.domain.label_board import LabelEntry, ValuationLabelBoard
from app.valuation.domain.valuation import ValuationLabel


def _entry_row(entry: LabelEntry) -> dict[str, object]:
    return {
        "symbol_id": entry.symbol_id.value,
        "label": entry.label.value,
        "score": entry.score,
        "period": entry.period.value,
        "last_price_date": entry.last_price_date,
    }


def _announcement_row(symbol_id: SymbolId, announced: AnnouncedLabel) -> dict[str, object]:
    return {
        "symbol_id": symbol_id.value,
        "announced_label": announced.label.value,
        "last_price_date": announced.last_price_date,
    }


class SqlLabelBoardRepository:
    """The board's entries live in `label_board`, its announced labels in `label_announcement`
    (a dropped entry keeps its announced label).

    Both are read as plain columns, not entities: the dispatcher runs a pass's handlers in one
    session, and entities an earlier handler loaded would come back with their pre-save values.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self) -> ValuationLabelBoard:
        entries = await self._session.execute(
            select(
                LabelBoardRow.symbol_id,
                LabelBoardRow.label,
                LabelBoardRow.score,
                LabelBoardRow.period,
                LabelBoardRow.last_price_date,
            )
        )
        announced = await self._session.execute(
            select(
                LabelAnnouncementRow.symbol_id,
                LabelAnnouncementRow.announced_label,
                LabelAnnouncementRow.last_price_date,
            )
        )
        return ValuationLabelBoard(
            (
                LabelEntry(
                    SymbolId(r.symbol_id),
                    ValuationLabel(r.label),
                    r.score,
                    PeriodPreset(r.period),
                    r.last_price_date,
                )
                for r in entries
            ),
            announced={
                SymbolId(r.symbol_id): AnnouncedLabel(
                    ValuationLabel(r.announced_label), r.last_price_date
                )
                for r in announced
            },
        )

    async def save(self, board: ValuationLabelBoard) -> None:
        if board.changed:
            stmt = insert(LabelBoardRow).values(
                [_entry_row(e) for e in sorted(board.changed, key=lambda e: e.symbol_id.value)]
            )
            await self._session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[LabelBoardRow.symbol_id],
                    set_={
                        "label": stmt.excluded.label,
                        "score": stmt.excluded.score,
                        "period": stmt.excluded.period,
                        "last_price_date": stmt.excluded.last_price_date,
                    },
                )
            )
        if board.removed:
            await self._session.execute(
                delete(LabelBoardRow).where(
                    LabelBoardRow.symbol_id.in_([s.value for s in board.removed])
                )
            )
        if board.announcements_changed:
            stmt = insert(LabelAnnouncementRow).values(
                [
                    _announcement_row(s, board.announced[s])
                    for s in sorted(board.announcements_changed, key=lambda s: s.value)
                ]
            )
            await self._session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[LabelAnnouncementRow.symbol_id],
                    set_={
                        "announced_label": stmt.excluded.announced_label,
                        "last_price_date": stmt.excluded.last_price_date,
                    },
                )
            )


class SqlLabelBoardReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def read(
        self, symbol_ids: Sequence[SymbolId], *, after: SymbolId | None, limit: int | None
    ) -> Sequence[SymbolLabelView]:
        if not symbol_ids:
            return []
        query = (
            select(
                LabelBoardRow.symbol_id,
                LabelBoardRow.label,
                LabelBoardRow.score,
                LabelBoardRow.period,
                LabelBoardRow.last_price_date,
            )
            .where(LabelBoardRow.symbol_id.in_([s.value for s in symbol_ids]))
            .order_by(LabelBoardRow.symbol_id)
        )
        if after is not None:
            query = query.where(LabelBoardRow.symbol_id > after.value)
        if limit is not None:
            query = query.limit(limit)
        rows = (await self._session.execute(query)).all()
        return [
            SymbolLabelView(
                SymbolId(r.symbol_id),
                ValuationLabel(r.label),
                r.score,
                PeriodPreset(r.period),
                r.last_price_date,
            )
            for r in rows
        ]
