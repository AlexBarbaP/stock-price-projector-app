"""Ports of the Box 3 rates."""

from collections.abc import Sequence
from typing import Protocol

from app.taxation.domain.box3_rates import Box3Rates


class Box3RatesRepository(Protocol):
    async def save(self, rates: Box3Rates) -> None:
        """Create the year's rates, or replace them."""
        ...


class Box3RatesReader(Protocol):
    async def get(self, year: int) -> Box3Rates | None:
        """The year's rates; `None` when the owner has entered none."""
        ...

    async def list_all(self) -> Sequence[Box3Rates]:
        """Every year with rates, ordered by year. At most one row per year, so bounded."""
        ...
