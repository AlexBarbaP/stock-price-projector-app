"""Analysis period (preset or custom dates) and the period suggestion rule."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum
from itertools import pairwise

from app.shared_kernel.date_range import DateRange
from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.sell_window import DAYS_PER_MONTH, DAYS_PER_YEAR, SellWindow, add_months


class PeriodPreset(StrEnum):
    SIX_MONTHS = "6M"
    ONE_YEAR = "1Y"
    THREE_YEARS = "3Y"
    FIVE_YEARS = "5Y"
    TEN_YEARS = "10Y"
    MAX = "MAX"


_PRESET_MONTHS = {
    PeriodPreset.SIX_MONTHS: 6,
    PeriodPreset.ONE_YEAR: 12,
    PeriodPreset.THREE_YEARS: 36,
    PeriodPreset.FIVE_YEARS: 60,
    PeriodPreset.TEN_YEARS: 120,
}


@dataclass(frozen=True, slots=True)
class AnalysisPeriod:
    """The stretch of past prices the models learn from: exactly one of a preset or a range."""

    preset: PeriodPreset | None = None
    custom_range: DateRange | None = None

    def __post_init__(self) -> None:
        if (self.preset is None) == (self.custom_range is None):
            raise InvalidValueError("an analysis period is either a preset or a custom range")

    @classmethod
    def of(cls, preset: PeriodPreset) -> AnalysisPeriod:
        return cls(preset=preset)

    @classmethod
    def custom(cls, range_: DateRange) -> AnalysisPeriod:
        return cls(custom_range=range_)

    def resolve(self, first_date: date, last_date: date) -> DateRange:
        """The dates this period covers in a series running from `first_date` to `last_date`."""
        if self.custom_range is not None:
            if self.custom_range.end > last_date:
                raise InvalidValueError(
                    f"custom period ends {self.custom_range.end}, "
                    f"after the last price date {last_date}"
                )
            return self.custom_range
        months = _PRESET_MONTHS.get(self.preset) if self.preset else None
        if months is None:
            return DateRange(first_date, last_date)
        start = add_months(last_date, -months) + timedelta(days=1)
        return DateRange(max(start, first_date), last_date)

    def length_days(self, first_date: date, last_date: date) -> int:
        return self.resolve(first_date, last_date).days

    def display(self) -> str:
        """The period for a sentence: a preset as its code, a custom range as the app's
        `formatDate` shows it (nl-NL short months: "2 mrt 2015 to 30 nov 2020"); `str` stays
        the canonical text."""
        if self.custom_range is None:
            return str(self.preset)
        return f"{_display_date(self.custom_range.start)} to {_display_date(self.custom_range.end)}"

    def __str__(self) -> str:
        if self.custom_range is not None:
            return f"{self.custom_range.start.isoformat()}..{self.custom_range.end.isoformat()}"
        return str(self.preset)


_MONTHS = ("jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec")


def _display_date(day: date) -> str:
    return f"{day.day} {_MONTHS[day.month - 1]} {day.year}"


@dataclass(frozen=True, slots=True)
class PeriodSuggestionRule:
    """Suggests a period for a sell window: the first step whose nominal days cover the
    window, else `longer`."""

    steps: tuple[tuple[float, PeriodPreset], ...] = (
        (DAYS_PER_MONTH, PeriodPreset.ONE_YEAR),
        (6 * DAYS_PER_MONTH, PeriodPreset.THREE_YEARS),
        (2 * DAYS_PER_YEAR, PeriodPreset.FIVE_YEARS),
    )
    longer: PeriodPreset = PeriodPreset.MAX

    def __post_init__(self) -> None:
        bounds = [max_days for max_days, _ in self.steps]
        if any(b <= 0 for b in bounds) or any(a >= b for a, b in pairwise(bounds)):
            raise InvalidValueError("period suggestion steps must be positive, strictly increasing")

    def suggest(self, window: SellWindow) -> PeriodPreset:
        for max_days, preset in self.steps:
            if window.nominal_days <= max_days:
                return preset
        return self.longer
