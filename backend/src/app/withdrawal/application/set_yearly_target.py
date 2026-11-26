"""Command: set the yearly target and dividends flag of one Withdrawal year."""

from decimal import Decimal

from app.shared_kernel.money import Money
from app.withdrawal.application.ports.outbound.repositories import WithdrawalYearRepository
from app.withdrawal.domain.withdrawal_year import YEAR_CURRENCY, WithdrawalYear


class SetYearlyTarget:
    def __init__(self, years: WithdrawalYearRepository) -> None:
        self._years = years

    async def __call__(
        self, *, year: int, target: Decimal, dividends_count: bool = True
    ) -> WithdrawalYear:
        """Raises `InvalidValueError` when the year or the target breaks an invariant."""
        money = Money(target, YEAR_CURRENCY)
        current = await self._years.get(year)
        updated = (
            WithdrawalYear(year, money, dividends_count)
            if current is None
            else current.revise(money, dividends_count)
        )
        await self._years.save(updated)
        return updated
