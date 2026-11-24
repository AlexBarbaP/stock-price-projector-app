"""SQLAlchemy `SymbolReader`: read-side projection into `SymbolView`."""

from collections.abc import Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.adapters.outbound.tables import SymbolRow
from app.marketdata.application.queries.views import SymbolView
from app.marketdata.domain.symbol import BackfillState
from app.shared_kernel.symbol_id import SymbolId


def view_of(row: SymbolRow) -> SymbolView:
    return SymbolView(
        id=row.id,
        isin=row.isin,
        exchange=row.exchange,
        ticker=row.ticker,
        name=row.name,
        currency=row.currency,
        first_trading_date=row.first_trading_date,
        backfill_state=BackfillState(row.backfill_state),
        backfill_finished_at=row.backfill_finished_at,
    )


class SqlSymbolReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def page(self, *, after: SymbolId | None, limit: int) -> list[SymbolView]:
        stmt = select(SymbolRow).order_by(SymbolRow.id)
        if after is not None:
            stmt = stmt.where(SymbolRow.id > after.value)
        rows = await self._session.scalars(stmt.limit(limit))
        return [view_of(row) for row in rows]

    async def get(self, symbol_id: SymbolId) -> SymbolView | None:
        row = await self._session.get(SymbolRow, symbol_id.value)
        return None if row is None else view_of(row)

    async def views(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, SymbolView]:
        if not symbol_ids:
            return {}
        rows = await self._session.scalars(
            select(SymbolRow).where(SymbolRow.id.in_([i.value for i in symbol_ids]))
        )
        return {SymbolId(row.id): view_of(row) for row in rows}

    async def all_ids(self) -> Sequence[SymbolId]:
        ids = await self._session.scalars(select(SymbolRow.id).order_by(SymbolRow.id))
        return [SymbolId(i) for i in ids]
