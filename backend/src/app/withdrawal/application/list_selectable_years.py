"""Query: the Withdrawal years the Settings form offers, this year and next year."""

from dataclasses import dataclass

from app.shared_kernel.clock import Clock
from app.withdrawal.application.owner_today import owner_today


@dataclass(frozen=True, slots=True)
class SelectableYears:
    current: int
    """This year by the owner's Amsterdam date."""
    years: tuple[int, ...]
    """This year, then next year."""


class ListSelectableYears:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    def __call__(self) -> SelectableYears:
        current = owner_today(self._clock).year
        return SelectableYears(current, (current, current + 1))
