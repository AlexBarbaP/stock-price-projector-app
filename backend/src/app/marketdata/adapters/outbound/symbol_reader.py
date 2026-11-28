"""SQLAlchemy `SymbolReader`: read-side projection into `SymbolView`."""

from collections.abc import Mapping, Sequence

from sqlalchemy import func, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.marketdata.adapters.outbound.tables import SymbolRow
from app.marketdata.application.ports.outbound.symbol_reader import SymbolCursor
from app.marketdata.application.queries.views import SymbolView
from app.marketdata.domain.listing import ListingKey
from app.marketdata.domain.symbol import BackfillState
from app.marketdata.domain.venue import venue_name
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId


def view_of(row: SymbolRow) -> SymbolView:
    return SymbolView(
        id=row.id,
        isin=row.isin,
        exchange=row.exchange,
        exchange_name=venue_name(row.exchange),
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

    async def page(self, *, after: SymbolCursor | None, limit: int) -> list[SymbolView]:
        name = func.lower(SymbolRow.name)
        stmt = select(SymbolRow).order_by(name, SymbolRow.id)
        if after is not None:
            stmt = stmt.where(
                tuple_(name, SymbolRow.id) > tuple_(func.lower(after.name), after.symbol_id.value)
            )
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

    async def views_by_isins(self, isins: Sequence[ISIN]) -> Mapping[ISIN, Sequence[SymbolView]]:
        if not isins:
            return {}
        rows = await self._session.scalars(
            select(SymbolRow)
            .where(SymbolRow.isin.in_({i.value for i in isins}))
            .order_by(SymbolRow.id)
        )
        found: dict[ISIN, list[SymbolView]] = {}
        for row in rows:
            found.setdefault(ISIN(row.isin), []).append(view_of(row))
        return found

    async def all_ids(self) -> Sequence[SymbolId]:
        ids = await self._session.scalars(select(SymbolRow.id).order_by(SymbolRow.id))
        return [SymbolId(i) for i in ids]

    async def symbol_ids_of_listings(
        self, listings: Sequence[ListingKey]
    ) -> Mapping[ListingKey, SymbolId]:
        if not listings:
            return {}
        wanted = set(listings)
        rows = await self._session.execute(
            select(SymbolRow.id, SymbolRow.isin, SymbolRow.exchange, SymbolRow.ticker).where(
                SymbolRow.isin.in_({isin.value for isin, _, _ in listings})
            )
        )
        found = {
            ListingKey(ISIN(isin), exchange, ticker): SymbolId(id_)
            for id_, isin, exchange, ticker in rows
        }
        return {key: symbol_id for key, symbol_id in found.items() if key in wanted}
