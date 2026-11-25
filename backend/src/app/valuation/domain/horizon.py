"""Horizon: the sell window laid over the calendar from the last price date.

It also carries today's price (the series' last close, on `last_date`): the models learn from
the analysis period but always project and score from the last close (spec 08, Grill
Decisions 1 and 11), even when a custom period ends earlier.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date, timedelta

from app.shared_kernel.errors import InvalidValueError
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
    """`last_close` is today's price: the last close overall, dated `last_date`."""

    last_date: date
    last_close: float
    end_date: date
    years: float
    steps: int
    short: bool

    def __post_init__(self) -> None:
        if not math.isfinite(self.last_close) or self.last_close <= 0:
            raise InvalidValueError(f"today's price must be finite and > 0, got {self.last_close}")

    @classmethod
    def of(cls, window: SellWindow, last_date: date, last_close: float) -> Horizon:
        end = window.end_date(last_date)
        return cls(
            last_date=last_date,
            last_close=last_close,
            end_date=end,
            years=(end - last_date).days / DAYS_PER_YEAR,
            steps=weekdays_after(last_date, end),
            short=window.is_short(),
        )
