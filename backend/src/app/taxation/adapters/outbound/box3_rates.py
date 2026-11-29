"""Postgres adapters of the Box 3 rates ports (schema `taxation`)."""

from collections.abc import Sequence

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared_kernel import Money
from app.taxation.adapters.outbound.tables import Box3RatesRow as Row
from app.taxation.domain.box3_rates import EUR, Box3Rates


def _domain(row: Row) -> Box3Rates:
    return Box3Rates(
        year=row.year,
        deemed_return=row.deemed_return,
        allowance_per_person=Money(row.allowance_per_person, EUR),
        rate=row.rate,
        fiscal_partner=row.fiscal_partner,
        owners_allocation=row.owners_allocation,
    )


class SqlBox3RatesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, rates: Box3Rates) -> None:
        values = {
            "deemed_return": rates.deemed_return,
            "allowance_per_person": rates.allowance_per_person.amount,
            "rate": rates.rate,
            "fiscal_partner": rates.fiscal_partner,
            "owners_allocation": rates.owners_allocation,
        }
        await self._session.execute(
            insert(Row)
            .values(year=rates.year, **values)
            .on_conflict_do_update(index_elements=[Row.year], set_=values)
        )

    async def delete(self, year: int) -> None:
        await self._session.execute(delete(Row).where(Row.year == year))


class SqlBox3RatesReader:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, year: int) -> Box3Rates | None:
        row = await self._session.get(Row, year)
        return None if row is None else _domain(row)

    async def list_all(self) -> Sequence[Box3Rates]:
        rows = await self._session.scalars(select(Row).order_by(Row.year))
        return [_domain(row) for row in rows]
