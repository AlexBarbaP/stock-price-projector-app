"""Command: remove the Box 3 rates of one year."""

from app.taxation.application.ports.outbound.box3_rates import Box3RatesRepository


class DeleteBox3Rates:
    def __init__(self, rates: Box3RatesRepository) -> None:
        self._rates = rates

    async def __call__(self, year: int) -> None:
        """Idempotent: a year without rates is left as it is."""
        await self._rates.delete(year)
