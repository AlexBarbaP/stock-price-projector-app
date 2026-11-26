"""SQLAlchemy store of the Lifetime snapshots (one row per year)."""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money
from app.withdrawal.adapters.outbound.tables import LifetimeSnapshotRow
from app.withdrawal.domain.lifetime_snapshot import LifetimeSnapshot
from app.withdrawal.domain.withdrawal_year import YEAR_CURRENCY


def _snapshot(row: LifetimeSnapshotRow) -> LifetimeSnapshot:
    return LifetimeSnapshot.restore(
        row.year,
        Money(row.target, YEAR_CURRENCY),
        row.median_months,
        row.pessimistic_months,
        row.horizon_months,
        row.computed_at,
    )


class SqlLifetimeSnapshots:
    """`LifetimeSnapshotRepository` and `LifetimeSnapshotReader`."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, snapshot: LifetimeSnapshot) -> None:
        values = {
            "target": round_money(snapshot.target.amount),
            "median_months": snapshot.result.median.months,
            "pessimistic_months": snapshot.result.pessimistic.months,
            "horizon_months": snapshot.result.horizon_months,
            "computed_at": snapshot.computed_at,
        }
        await self._session.execute(
            insert(LifetimeSnapshotRow)
            .values(year=snapshot.year, **values)
            .on_conflict_do_update(index_elements=[LifetimeSnapshotRow.year], set_=values)
        )

    async def page(self, before_year: int | None, limit: int) -> list[LifetimeSnapshot]:
        query = select(LifetimeSnapshotRow).order_by(LifetimeSnapshotRow.year.desc()).limit(limit)
        if before_year is not None:
            query = query.where(LifetimeSnapshotRow.year < before_year)
        return [_snapshot(row) for row in (await self._session.execute(query)).scalars()]
