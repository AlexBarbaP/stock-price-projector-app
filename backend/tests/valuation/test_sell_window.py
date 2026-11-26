"""Sell window: bounds, calendar end date, nominal days, short windows, presets."""

from datetime import date, timedelta

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.sell_window import SellWindow, WindowUnit


@pytest.mark.parametrize(
    ("amount", "unit"),
    [
        (0, WindowUnit.WEEKS),
        (61, WindowUnit.MONTHS),
        (261, WindowUnit.WEEKS),
        (6, WindowUnit.YEARS),
    ],
)
def test_sell_window_outside_one_week_to_five_years_raises(amount: int, unit: WindowUnit) -> None:
    with pytest.raises(InvalidValueError):
        SellWindow(amount, unit)


@pytest.mark.parametrize(
    "window",
    [
        SellWindow(5, WindowUnit.YEARS),
        SellWindow(60, WindowUnit.MONTHS),
        SellWindow(1, WindowUnit.WEEKS),
    ],
)
def test_sell_window_bounds_are_inclusive(window: SellWindow) -> None:
    assert window.amount >= 1


@pytest.mark.parametrize(
    ("window", "start", "end"),
    [
        (SellWindow.weeks(2), date(2026, 11, 20), date(2026, 12, 4)),
        (SellWindow.months(1), date(2026, 1, 31), date(2026, 2, 28)),
        (SellWindow.months(1), date(2024, 1, 31), date(2024, 2, 29)),
        (SellWindow.years(1), date(2024, 2, 29), date(2025, 2, 28)),
        (SellWindow.months(3), date(2026, 11, 20), date(2027, 2, 20)),
    ],
)
def test_sell_window_end_date_is_calendar_based(window: SellWindow, start: date, end: date) -> None:
    assert window.end_date(start) == end


def test_constructors_name_the_unit() -> None:
    assert SellWindow.weeks(3) == SellWindow(3, WindowUnit.WEEKS)
    assert SellWindow.months(6) == SellWindow(6, WindowUnit.MONTHS)
    assert SellWindow.years(2) == SellWindow(2, WindowUnit.YEARS)


@pytest.mark.parametrize(
    ("window", "days"),
    [(SellWindow.weeks(2), 14.0), (SellWindow.months(2), 60.875), (SellWindow.years(1), 365.25)],
)
def test_nominal_days(window: SellWindow, days: float) -> None:
    assert window.nominal_days == days


@pytest.mark.parametrize(
    ("window", "short"),
    [
        (SellWindow.weeks(13), True),
        (SellWindow.months(3), True),
        (SellWindow.weeks(14), False),
        (SellWindow.months(4), False),
        (SellWindow.years(1), False),
    ],
)
def test_is_short_up_to_three_months(window: SellWindow, short: bool) -> None:
    assert window.is_short() is short


def test_presets_and_longest() -> None:
    assert [str(w) for w in SellWindow.PRESETS] == ["1M", "3M", "6M", "1Y", "2Y", "5Y"]
    assert SellWindow.years(5) == SellWindow.LONGEST
    assert str(SellWindow.weeks(2)) == "2W"


valid_windows = st.one_of(
    st.integers(1, 260).map(SellWindow.weeks),
    st.integers(1, 60).map(SellWindow.months),
    st.integers(1, 5).map(SellWindow.years),
)


@given(window=valid_windows, start=st.dates(date(1990, 1, 1), date(2100, 12, 31)))
def test_any_valid_window_ends_after_its_base_date(window: SellWindow, start: date) -> None:
    end = window.end_date(start)
    assert end > start
    assert end - start <= timedelta(days=5 * 366)
    assert window.nominal_days <= 5 * 365.25


@pytest.mark.parametrize(
    "window",
    [
        SellWindow.weeks(1),
        SellWindow.weeks(26),
        SellWindow.months(1),
        SellWindow.months(3),
        SellWindow.years(1),
        SellWindow.years(5),
    ],
    ids=str,
)
def test_end_dates_of_many_days_equal_each_days_end_date(window: SellWindow) -> None:
    # Every day of 2023 to 2025: month ends, 29 February 2024 and its anniversaries.
    days = [date(2023, 1, 1) + timedelta(days=i) for i in range(3 * 365 + 1)]

    ends = window.end_dates(np.array(days, dtype="datetime64[D]"))

    assert ends.tolist() == [window.end_date(day) for day in days]
