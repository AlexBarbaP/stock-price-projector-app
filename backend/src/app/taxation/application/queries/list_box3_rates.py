"""Query: every year that has Box 3 rates, and the current and next year when they have none."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.shared_kernel.clock import Clock
from app.taxation.application.ports.outbound.box3_rates import Box3RatesReader
from app.taxation.domain.box3_rates import Box3Rates


@dataclass(frozen=True, slots=True)
class Box3RatesList:
    items: Sequence[Box3Rates]
    """Newest year first."""
    years_without_rates: Sequence[int]
    """Next year and this year, newest first, when the owner has entered no rates for them."""
    current_year: int
    """This year by the Clock: the default tax year."""
    last_year: int
    """Next year by the Clock: the newest year the estimate and the rates accept."""


class ListBox3Rates:
    def __init__(self, reader: Box3RatesReader, clock: Clock) -> None:
        self._reader = reader
        self._clock = clock

    async def __call__(self) -> Box3RatesList:
        items = sorted(await self._reader.list_all(), key=lambda r: r.year, reverse=True)
        entered = {rates.year for rates in items}
        this_year = self._clock.today().year
        missing = [year for year in (this_year + 1, this_year) if year not in entered]
        return Box3RatesList(items, missing, current_year=this_year, last_year=this_year + 1)
