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


class SqlLabelBoardRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self) -> ValuationLabelBoard:
        rows = (await self._session.execute(select(LabelBoardRow))).scalars().all()
        return ValuationLabelBoard(
            LabelEntry(
                SymbolId(r.symbol_id),
                ValuationLabel(r.label),
                r.score,
                PeriodPreset(r.period),
                r.last_price_date,
            )
            for r in rows
        )

    async def save(self, board: ValuationLabelBoard) -> None:
        if board.changed:
            stmt = insert(LabelBoardRow).values(
                [
                    {
                        "symbol_id": e.symbol_id.value,
                        "label": e.label.value,
                        "score": e.score,
                        "period": e.period.value,
                        "last_price_date": e.last_price_date,
                    }
                    for e in board.changed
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
