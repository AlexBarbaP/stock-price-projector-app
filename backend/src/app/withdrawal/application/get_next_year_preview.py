"""Query: the Next-year preview. Reads two Yearly targets in one call; stores and publishes
nothing."""

from app.shared_kernel.clock import Clock
from app.withdrawal.application.owner_today import owner_today
from app.withdrawal.application.ports.outbound.repositories import WithdrawalYearReader
from app.withdrawal.domain.next_year_preview import NextYearPreview, next_year_preview


class GetNextYearPreview:
    def __init__(self, years: WithdrawalYearReader, clock: Clock) -> None:
        self._years = years
        self._clock = clock

    async def __call__(self) -> NextYearPreview:
        current = owner_today(self._clock).year
        stored = await self._years.get_many([current + 1, current])
        own = stored.get(current + 1)
        previous = stored.get(current)
        return next_year_preview(
            current + 1,
            None if own is None else own.target,
            None if previous is None else previous.target,
        )
