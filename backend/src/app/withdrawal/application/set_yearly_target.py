"""Command: set the yearly target and dividends flag of one Withdrawal year."""

from decimal import Decimal

from app.ports.events import EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.shared_kernel.money import Money
from app.withdrawal.application.api import YearlyTargetSet
from app.withdrawal.application.ports.outbound.repositories import WithdrawalYearRepository
from app.withdrawal.domain.withdrawal_year import YEAR_CURRENCY, WithdrawalYear


class SetYearlyTarget:
    def __init__(
        self,
        years: WithdrawalYearRepository,
        events: EventPublisher,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._years = years
        self._events = events
        self._clock = clock
        self._ids = ids

    async def __call__(
        self, *, year: int, target: Decimal, dividends_count: bool = True
    ) -> WithdrawalYear:
        """Raises `InvalidValueError` when the year or the target breaks an invariant.
        Publishes `YearlyTargetSet`; the plan recalculates from that event, not here."""
        money = Money(target, YEAR_CURRENCY)
        current = await self._years.get(year)
        updated = (
            WithdrawalYear(year, money, dividends_count)
            if current is None
            else current.revise(money, dividends_count)
        )
        await self._years.save(updated)
        await self._events.publish(
            YearlyTargetSet(event_id=self._ids.new_id(), occurred_at=self._clock.now(), year=year)
        )
        return updated
