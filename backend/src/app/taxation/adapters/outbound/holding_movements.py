"""Postgres adapters of the holding movement ports (schema `taxation`)."""

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import func, literal, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared_kernel.symbol_id import SymbolId
from app.taxation.adapters.outbound.tables import HoldingMovementRow as Row
from app.taxation.domain.holding_movement import HoldingMovement


def _values(m: HoldingMovement, *, tombstone: bool) -> dict[str, object]:
    return {
        "transaction_id": m.transaction_id,
        "symbol_id": m.symbol_id.value,
        "trade_date": m.trade_date,
        "shares_change": Decimal(0) if tombstone else m.shares_change,
        "last_event_id": m.last_event_id,
        "tombstone": tombstone,
    }


class SqlHoldingMovementRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _upsert(self, movements: Sequence[HoldingMovement], *, tombstone: bool) -> None:
        # Within one statement a Transaction may appear twice; keep the latest event's movement.
        latest: dict[UUID, HoldingMovement] = {}
        for m in movements:
            kept = latest.get(m.transaction_id)
            if kept is None or kept.last_event_id < m.last_event_id:
                latest[m.transaction_id] = m
        if not latest:
            return
        insert = pg_insert(Row).values([_values(m, tombstone=tombstone) for m in latest.values()])
        excluded = insert.excluded
        await self._session.execute(
            insert.on_conflict_do_update(
                index_elements=[Row.transaction_id],
                set_={
                    "symbol_id": excluded.symbol_id,
                    "trade_date": excluded.trade_date,
                    "shares_change": excluded.shares_change,
                    "last_event_id": excluded.last_event_id,
                    "tombstone": excluded.tombstone,
                },
                where=(Row.last_event_id < excluded.last_event_id) & ~Row.tombstone,
            )
        )

    async def upsert(self, movements: Sequence[HoldingMovement]) -> None:
        await self._upsert(movements, tombstone=False)

    async def tombstone(self, movements: Sequence[HoldingMovement]) -> None:
        await self._upsert(movements, tombstone=True)

    async def clear(self, transaction_id: UUID, event_id: UUID) -> None:
        await self._session.execute(
            update(Row)
            .where(
                Row.transaction_id == transaction_id,
                Row.last_event_id < event_id,
                ~Row.tombstone,
            )
            .values(shares_change=Decimal(0), last_event_id=event_id)
        )


class SqlSharesHeldReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def shares_before(self, day: date) -> Mapping[SymbolId, Decimal]:
        shares = func.sum(Row.shares_change)
        rows = await self._session.execute(
            select(Row.symbol_id, shares)
            .where(Row.trade_date < day, ~Row.tombstone)
            .group_by(Row.symbol_id)
            .having(shares != literal(0))
        )
        return {SymbolId(symbol_id): total for symbol_id, total in rows}

    async def first_year(self) -> int | None:
        first = await self._session.scalar(select(func.min(Row.trade_date)).where(~Row.tombstone))
        return None if first is None else first.year
