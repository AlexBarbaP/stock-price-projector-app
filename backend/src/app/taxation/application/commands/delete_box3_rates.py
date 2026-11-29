"""Command: remove the Box 3 rates of one year."""

from app.shared_kernel import Clock
from app.taxation.application.ports.outbound.box3_rates import Box3RatesRepository
from app.taxation.domain.box3_rates import require_year


class DeleteBox3Rates:
    def __init__(self, rates: Box3RatesRepository, clock: Clock) -> None:
        self._rates = rates
        self._clock = clock

    async def __call__(self, year: int) -> None:
        """Idempotent: a year without rates is left as it is. Raises `InvalidBox3RatesError`
        for a year outside 2000 to next year, like saving."""
        require_year(year, self._clock.today().year + 1)
        await self._rates.delete(year)
