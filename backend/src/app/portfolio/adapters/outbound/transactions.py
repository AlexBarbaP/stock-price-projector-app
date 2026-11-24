"""SQLAlchemy `TransactionReadModel` on the caller's session: projections, no aggregates."""

from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.portfolio.adapters.outbound.tables import TransactionTable
from app.portfolio.application.queries.views import TransactionFilters, TransactionRow
from app.portfolio.domain.transaction import TransactionSource, TransactionType
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId


class SqlTransactionReadModel:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(
        self, filters: TransactionFilters, after: tuple[date, UUID] | None, limit: int
    ) -> list[TransactionRow]:
        t = TransactionTable
        query = select(*_COLUMNS).order_by(t.trade_date.desc(), t.id.desc()).limit(limit)
        if filters.symbol_id is not None:
            query = query.where(t.symbol_id == filters.symbol_id.value)
        if filters.type is not None:
            query = query.where(t.type == filters.type.value)
        if filters.source is not None:
            query = query.where(t.source == filters.source.value)
        if filters.from_date is not None:
            query = query.where(t.trade_date >= filters.from_date)
        if filters.to_date is not None:
            query = query.where(t.trade_date <= filters.to_date)
        if after is not None:
            day, last_id = after
            query = query.where(or_(t.trade_date < day, and_(t.trade_date == day, t.id < last_id)))
        return [_row(r) for r in await self._session.execute(query)]

    async def all_ledger_rows(self) -> list[TransactionRow]:
        return await self._ledger_rows(None)

    async def ledger_rows(self, symbol_id: SymbolId) -> list[TransactionRow]:
        return await self._ledger_rows(symbol_id)

    async def cash_flows(self, period: DateRange | None) -> list[TransactionRow]:
        t = TransactionTable
        query = select(*_COLUMNS).order_by(t.trade_date, t.recorded_seq)
        if period is not None:
            query = query.where(t.trade_date >= period.start, t.trade_date <= period.end)
        return [_row(r) for r in await self._session.execute(query)]

    async def _ledger_rows(self, symbol_id: SymbolId | None) -> list[TransactionRow]:
        """Recording order (`recorded_seq`): the replay's last tie-break (Grill Decision 7)."""
        t = TransactionTable
        query = select(*_COLUMNS).order_by(t.recorded_seq)
        if symbol_id is not None:
            query = query.where(t.symbol_id == symbol_id.value)
        return [_row(r) for r in await self._session.execute(query)]


_COLUMNS = (
    TransactionTable.id,
    TransactionTable.type,
    TransactionTable.trade_date,
    TransactionTable.symbol_id,
    TransactionTable.quantity,
    TransactionTable.price,
    TransactionTable.amount,
    TransactionTable.fees,
    TransactionTable.source,
    TransactionTable.external_reference,
)


def _row(r: Any) -> TransactionRow:
    return TransactionRow(
        id=r.id,
        type=TransactionType(r.type),
        trade_date=r.trade_date,
        symbol_id=None if r.symbol_id is None else SymbolId(r.symbol_id),
        symbol_name=None,
        ticker=None,
        quantity=r.quantity,
        price=r.price,
        amount=r.amount,
        fees=r.fees,
        source=TransactionSource(r.source),
        external_reference=r.external_reference,
    )
