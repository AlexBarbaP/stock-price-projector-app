"""Query: every year that has Box 3 rates, and the current and next year when they have none."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.shared_kernel.clock import Clock
from app.taxation.application.ports.outbound.box3_rates import Box3RatesReader
from app.taxation.domain.box3_rates import Box3Rates


@dataclass(frozen=True, slots=True)
class Box3RatesList:
    items: Sequence[Box3Rates]
    years_without_rates: Sequence[int]
    """This year and next year, ascending, when the owner has entered no rates for them."""


class ListBox3Rates:
    def __init__(self, reader: Box3RatesReader, clock: Clock) -> None:
        self._reader = reader
        self._clock = clock

    async def __call__(self) -> Box3RatesList:
        items = await self._reader.list_all()
        entered = {rates.year for rates in items}
        this_year = self._clock.today().year
        missing = [year for year in (this_year, this_year + 1) if year not in entered]
        return Box3RatesList(items, missing)
