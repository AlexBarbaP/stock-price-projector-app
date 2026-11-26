"""Query: one Withdrawal year with the previous year's target."""

from dataclasses import dataclass
from decimal import Decimal

from app.withdrawal.application.ports.outbound.repositories import WithdrawalYearReader


@dataclass(frozen=True, slots=True)
class WithdrawalYearView:
    year: int
    target: Decimal | None
    """None while no target is set for the year."""
    dividends_count: bool
    previous_target: Decimal | None
    """The target of the year before, to prefill a form; never copied automatically."""


class GetWithdrawalYear:
    def __init__(self, years: WithdrawalYearReader) -> None:
        self._years = years

    async def __call__(self, year: int) -> WithdrawalYearView:
        stored = await self._years.get_many([year, year - 1])
        current = stored.get(year)
        previous = stored.get(year - 1)
        return WithdrawalYearView(
            year=year,
            target=None if current is None else current.target.amount,
            dividends_count=True if current is None else current.dividends_count,
            previous_target=None if previous is None else previous.target.amount,
        )
