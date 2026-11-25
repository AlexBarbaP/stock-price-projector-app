"""Command: create or replace the Box 3 rates of one year."""

from decimal import Decimal

from app.shared_kernel import Clock, Money
from app.taxation.application.ports.outbound.box3_rates import Box3RatesRepository
from app.taxation.domain.box3_rates import Box3Rates


class SaveBox3Rates:
    def __init__(self, rates: Box3RatesRepository, clock: Clock) -> None:
        self._rates = rates
        self._clock = clock

    async def __call__(
        self,
        *,
        year: int,
        deemed_return: Decimal,
        allowance_per_person: Money,
        rate: Decimal,
        fiscal_partner: bool,
        owners_allocation: Decimal | None,
    ) -> Box3Rates:
        """Raises `InvalidBox3RatesError` and saves nothing when a value breaks an invariant."""
        rates = Box3Rates.define(
            year=year,
            deemed_return=deemed_return,
            allowance_per_person=allowance_per_person,
            rate=rate,
            fiscal_partner=fiscal_partner,
            owners_allocation=owners_allocation,
            latest_year=self._clock.today().year + 1,
        )
        await self._rates.save(rates)
        return rates
