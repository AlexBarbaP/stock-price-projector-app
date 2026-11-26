"""SQLAlchemy repositories of the Withdrawal year and the Withdrawal settings."""

from collections.abc import Mapping, Sequence

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared_kernel.money import Money
from app.withdrawal.adapters.outbound.tables import WithdrawalSettingsRow, WithdrawalYearRow
from app.withdrawal.domain.portfolio_label import ValuationScaling
from app.withdrawal.domain.withdrawal_settings import WithdrawalSettings
from app.withdrawal.domain.withdrawal_year import YEAR_CURRENCY, WithdrawalYear


def _year(row: WithdrawalYearRow) -> WithdrawalYear:
    return WithdrawalYear(row.year, Money(row.target, YEAR_CURRENCY), row.dividends_count)


class SqlWithdrawalYearRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, year: int) -> WithdrawalYear | None:
        row = (
            await self._session.execute(
                select(WithdrawalYearRow).where(WithdrawalYearRow.year == year)
            )
        ).scalar_one_or_none()
        return None if row is None else _year(row)

    async def get_many(self, years: Sequence[int]) -> Mapping[int, WithdrawalYear]:
        rows = (
            await self._session.execute(
                select(WithdrawalYearRow).where(WithdrawalYearRow.year.in_(list(years)))
            )
        ).scalars()
        return {row.year: _year(row) for row in rows}

    async def save(self, withdrawal_year: WithdrawalYear) -> None:
        values = {
            "target": withdrawal_year.target.amount,
            "dividends_count": withdrawal_year.dividends_count,
        }
        await self._session.execute(
            insert(WithdrawalYearRow)
            .values(year=withdrawal_year.year, **values)
            .on_conflict_do_update(index_elements=[WithdrawalYearRow.year], set_=values)
        )


class SqlWithdrawalSettingsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self) -> WithdrawalSettings:
        row = (await self._session.execute(select(WithdrawalSettingsRow))).scalar_one_or_none()
        if row is None:
            return WithdrawalSettings()
        return WithdrawalSettings(ValuationScaling(row.overpriced, row.on_price, row.underpriced))

    async def save(self, settings: WithdrawalSettings) -> None:
        values = {
            "overpriced": settings.scaling.overpriced,
            "on_price": settings.scaling.on_price,
            "underpriced": settings.scaling.underpriced,
        }
        await self._session.execute(
            insert(WithdrawalSettingsRow)
            .values(id=True, **values)
            .on_conflict_do_update(index_elements=[WithdrawalSettingsRow.id], set_=values)
        )
