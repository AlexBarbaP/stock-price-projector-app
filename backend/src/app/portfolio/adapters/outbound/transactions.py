"""SQLAlchemy `TransactionReadModel` on the caller's session: projections, no aggregates."""

from datetime import date
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.portfolio.adapters.outbound.tables import TransactionRow as TransactionTable
from app.portfolio.application.queries.views import TransactionFilters, TransactionRow
from app.portfolio.domain.transaction import TransactionSource, TransactionType


class SqlTransactionReadModel:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list(
        self, filters: TransactionFilters, after: tuple[date, UUID] | None, limit: int
    ) -> list[TransactionRow]:
        t = TransactionTable
        query = (
            select(
                t.id,
                t.type,
                t.trade_date,
                t.symbol_id,
                t.quantity,
                t.price,
                t.amount,
                t.fees,
                t.source,
                t.external_reference,
            )
            .order_by(t.trade_date.desc(), t.id.desc())
            .limit(limit)
        )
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
        return [
            TransactionRow(
                id=r.id,
                type=TransactionType(r.type),
                trade_date=r.trade_date,
                symbol_id=r.symbol_id,
                symbol_name=None,
                ticker=None,
                quantity=r.quantity,
                price=r.price,
                amount=r.amount,
                fees=r.fees,
                source=TransactionSource(r.source),
                external_reference=r.external_reference,
            )
            for r in await self._session.execute(query)
        ]
