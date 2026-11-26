"""Sell window: how soon the owner wants to sell, in weeks, months or years.

Calendar arithmetic gives the window end (counted from the last price date); nominal days
(week 7, month 30.4375, year 365.25) drive every "up to N months" comparison.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from typing import ClassVar

import numpy as np
from numpy.typing import NDArray

from app.shared_kernel.errors import InvalidValueError

type Days = NDArray[np.datetime64]

DAYS_PER_YEAR = 365.25
DAYS_PER_MONTH = DAYS_PER_YEAR / 12
MAX_NOMINAL_DAYS = 5 * DAYS_PER_YEAR
SHORT_NOMINAL_DAYS = 3 * DAYS_PER_MONTH


class WindowUnit(StrEnum):
    WEEKS = "W"
    MONTHS = "M"
    YEARS = "Y"


_NOMINAL_DAYS = {
    WindowUnit.WEEKS: 7.0,
    WindowUnit.MONTHS: DAYS_PER_MONTH,
    WindowUnit.YEARS: DAYS_PER_YEAR,
}


def add_months(day: date, months: int) -> date:
    """`day` moved by whole calendar months, the day clamped to the target month's end."""
    index = day.year * 12 + day.month - 1 + months
    year, month = divmod(index, 12)
    last = calendar.monthrange(year, month + 1)[1]
    return date(year, month + 1, min(day.day, last))


@dataclass(frozen=True, slots=True)
class SellWindow:
    """A sell window of 1 week up to 5 years."""

    PRESETS: ClassVar[tuple[SellWindow, ...]]
    LONGEST: ClassVar[SellWindow]

    amount: int
    unit: WindowUnit

    def __post_init__(self) -> None:
        if self.amount < 1 or self.nominal_days > MAX_NOMINAL_DAYS:
            raise InvalidValueError(f"sell window must be 1 week to 5 years, got {self}")

    @classmethod
    def weeks(cls, amount: int) -> SellWindow:
        return cls(amount, WindowUnit.WEEKS)

    @classmethod
    def months(cls, amount: int) -> SellWindow:
        return cls(amount, WindowUnit.MONTHS)

    @classmethod
    def years(cls, amount: int) -> SellWindow:
        return cls(amount, WindowUnit.YEARS)

    @property
    def nominal_days(self) -> float:
        return self.amount * _NOMINAL_DAYS[self.unit]

    def is_short(self) -> bool:
        """Up to 3 months (nominal days): the technical indicators give targets."""
        return self.nominal_days <= SHORT_NOMINAL_DAYS

    def end_date(self, from_date: date) -> date:
        if self.unit is WindowUnit.WEEKS:
            return from_date + timedelta(weeks=self.amount)
        months = self.amount * (12 if self.unit is WindowUnit.YEARS else 1)
        return add_months(from_date, months)

    def end_dates(self, from_dates: Days) -> Days:
        """`end_date` of every day in `from_dates` (datetime64[D]), without a per-day loop."""
        if self.unit is WindowUnit.WEEKS:
            return from_dates + np.timedelta64(7 * self.amount, "D")
        months = self.amount * (12 if self.unit is WindowUnit.YEARS else 1)
        month_start = from_dates.astype("datetime64[M]")
        day_offset = from_dates - month_start.astype("datetime64[D]")
        target = month_start + np.timedelta64(months, "M")
        target_first = target.astype("datetime64[D]")
        target_last = (target + np.timedelta64(1, "M")).astype("datetime64[D]") - np.timedelta64(
            1, "D"
        )
        return np.minimum(target_first + day_offset, target_last)

    def __str__(self) -> str:
        return f"{self.amount}{self.unit.value}"


SellWindow.PRESETS = (
    SellWindow.months(1),
    SellWindow.months(3),
    SellWindow.months(6),
    SellWindow.years(1),
    SellWindow.years(2),
    SellWindow.years(5),
)
SellWindow.LONGEST = SellWindow.years(5)
