"""SQLAlchemy `LabelBoardRepository` and `LabelBoardReader` on the caller's session."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.adapters.outbound.tables import LabelBoardRow
from app.valuation.application.results import SymbolLabelView
from app.valuation.domain.analysis_period import PeriodPreset
from app.valuation.domain.label_board import LabelEntry, ValuationLabelBoard
from app.valuation.domain.valuation import ValuationLabel


def _row(entry: LabelEntry, announced: ValuationLabel | None) -> dict[str, object]:
    return {
        "symbol_id": entry.symbol_id.value,
        "label": entry.label.value,
        "score": entry.score,
        "period": entry.period.value,
        "last_price_date": entry.last_price_date,
        "announced_label": None if announced is None else announced.value,
    }


class SqlLabelBoardRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self) -> ValuationLabelBoard:
        rows = (await self._session.execute(select(LabelBoardRow))).scalars().all()
        return ValuationLabelBoard(
            (
                LabelEntry(
                    SymbolId(r.symbol_id),
                    ValuationLabel(r.label),
                    r.score,
                    PeriodPreset(r.period),
                    r.last_price_date,
                )
                for r in rows
            ),
            announced={
                SymbolId(r.symbol_id): ValuationLabel(r.announced_label)
                for r in rows
                if r.announced_label is not None
            },
        )

    async def save(self, board: ValuationLabelBoard) -> None:
        dirty = {e.symbol_id for e in board.changed} | board.announcements_changed
        if dirty:
            stmt = insert(LabelBoardRow).values(
                [
                    _row(board.entries[s], board.announced.get(s))
                    for s in sorted(dirty, key=lambda s: s.value)
                ]
            )
            await self._session.execute(
                stmt.on_conflict_do_update(
                    index_elements=[LabelBoardRow.symbol_id],
                    set_={
                        "label": stmt.excluded.label,
                        "score": stmt.excluded.score,
                        "period": stmt.excluded.period,
                        "last_price_date": stmt.excluded.last_price_date,
                        "announced_label": stmt.excluded.announced_label,
                    },
                )
            )
        if board.removed:
            await self._session.execute(
                delete(LabelBoardRow).where(
                    LabelBoardRow.symbol_id.in_([s.value for s in board.removed])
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
            select(LabelBoardRow)
            .where(LabelBoardRow.symbol_id.in_([s.value for s in symbol_ids]))
            .order_by(LabelBoardRow.symbol_id)
        )
        if after is not None:
            query = query.where(LabelBoardRow.symbol_id > after.value)
        if limit is not None:
            query = query.limit(limit)
        rows = (await self._session.execute(query)).scalars().all()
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
