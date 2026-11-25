"""Horizon: the sell window laid over the calendar from the last price date."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from app.valuation.domain.sell_window import DAYS_PER_YEAR, SellWindow

_WEEKDAYS = 5


def weekdays_after(start: date, end: date) -> int:
    """Weekdays after `start` up to and including `end`."""
    days = (end - start).days
    full_weeks, rest = divmod(days, 7)
    tail = sum(1 for i in range(1, rest + 1) if (start + timedelta(days=i)).weekday() < _WEEKDAYS)
    return full_weeks * _WEEKDAYS + tail


@dataclass(frozen=True, slots=True)
class Horizon:
    last_date: date
    end_date: date
    years: float
    steps: int
    short: bool

    @classmethod
    def of(cls, window: SellWindow, last_date: date) -> Horizon:
        end = window.end_date(last_date)
        return cls(
            last_date=last_date,
            end_date=end,
            years=(end - last_date).days / DAYS_PER_YEAR,
            steps=weekdays_after(last_date, end),
            short=window.is_short(),
        )
