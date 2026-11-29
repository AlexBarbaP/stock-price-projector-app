"""Analysis period resolution, period suggestion rule and horizon."""

from datetime import date

import pytest

from app.shared_kernel.date_range import DateRange
from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset, PeriodSuggestionRule
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.sell_window import SellWindow

FIRST = date(2010, 1, 4)
LAST = date(2026, 11, 20)


@pytest.mark.parametrize(
    ("preset", "start"),
    [
        (PeriodPreset.ONE_YEAR, date(2025, 11, 21)),
        (PeriodPreset.SIX_MONTHS, date(2026, 5, 21)),
        (PeriodPreset.MAX, FIRST),
    ],
)
def test_preset_resolves_to_the_range_ending_on_the_last_price_date(
    preset: PeriodPreset, start: date
) -> None:
    assert AnalysisPeriod.of(preset).resolve(FIRST, LAST) == DateRange(start, LAST)


def test_preset_longer_than_the_series_clamps_at_the_first_date() -> None:
    first = date(2020, 1, 2)
    resolved = AnalysisPeriod.of(PeriodPreset.TEN_YEARS).resolve(first, LAST)
    assert resolved == DateRange(first, LAST)


def test_custom_range_resolves_to_itself() -> None:
    custom = DateRange(date(2015, 3, 2), date(2020, 6, 30))
    assert AnalysisPeriod.custom(custom).resolve(FIRST, LAST) == custom


def test_custom_range_ending_after_the_last_price_date_raises() -> None:
    period = AnalysisPeriod.custom(DateRange(date(2020, 1, 2), date(2026, 11, 21)))
    with pytest.raises(InvalidValueError):
        period.resolve(FIRST, LAST)


def test_length_days_counts_the_resolved_range() -> None:
    assert AnalysisPeriod.of(PeriodPreset.ONE_YEAR).length_days(FIRST, LAST) == 365


def test_period_text_is_canonical() -> None:
    assert str(AnalysisPeriod.of(PeriodPreset.MAX)) == "MAX"
    assert str(AnalysisPeriod.of(PeriodPreset.SIX_MONTHS)) == "6M"
    custom = AnalysisPeriod.custom(DateRange(date(2015, 3, 2), date(2020, 6, 30)))
    assert str(custom) == "2015-03-02..2020-06-30"


def test_period_display_uses_the_apps_date_format_for_a_custom_range() -> None:
    custom = AnalysisPeriod.custom(DateRange(date(2015, 3, 2), date(2020, 11, 30)))

    assert custom.display() == "2 mrt 2015 to 30 nov 2020"
    may_oct = AnalysisPeriod.custom(DateRange(date(2015, 5, 2), date(2020, 10, 30)))
    assert may_oct.display() == "2 mei 2015 to 30 okt 2020"
    assert AnalysisPeriod.of(PeriodPreset.SIX_MONTHS).display() == "6M"


@pytest.mark.parametrize(
    ("window", "suggested"),
    [
        (SellWindow.weeks(4), PeriodPreset.ONE_YEAR),
        (SellWindow.months(1), PeriodPreset.ONE_YEAR),
        (SellWindow.weeks(5), PeriodPreset.THREE_YEARS),
        (SellWindow.months(6), PeriodPreset.THREE_YEARS),
        (SellWindow.months(7), PeriodPreset.FIVE_YEARS),
        (SellWindow.weeks(104), PeriodPreset.FIVE_YEARS),
        (SellWindow.years(2), PeriodPreset.FIVE_YEARS),
        (SellWindow.months(25), PeriodPreset.MAX),
    ],
)
def test_default_period_suggestion(window: SellWindow, suggested: PeriodPreset) -> None:
    assert PeriodSuggestionRule().suggest(window) is suggested


def test_presets_suggest_their_default_periods() -> None:
    suggested = [PeriodSuggestionRule().suggest(w) for w in SellWindow.PRESETS]
    assert [str(p) for p in suggested] == ["1Y", "3Y", "3Y", "5Y", "5Y", "MAX"]


@pytest.mark.parametrize(
    "steps",
    [
        ((90.0, PeriodPreset.ONE_YEAR), (90.0, PeriodPreset.THREE_YEARS)),
        ((180.0, PeriodPreset.ONE_YEAR), (90.0, PeriodPreset.THREE_YEARS)),
        ((0.0, PeriodPreset.ONE_YEAR),),
    ],
)
def test_suggestion_rule_steps_must_strictly_increase(
    steps: tuple[tuple[float, PeriodPreset], ...],
) -> None:
    with pytest.raises(InvalidValueError):
        PeriodSuggestionRule(steps=steps, longer=PeriodPreset.MAX)


def test_horizon_from_a_friday_and_two_weeks() -> None:
    horizon = Horizon.of(SellWindow.weeks(2), date(2026, 11, 20), 101.5)
    assert horizon.last_date == date(2026, 11, 20)
    assert horizon.last_close == 101.5
    assert horizon.end_date == date(2026, 12, 4)
    assert horizon.steps == 10
    assert horizon.years == 14 / 365.25
    assert horizon.short is True


def test_horizon_steps_skip_the_weekend_after_a_wednesday() -> None:
    horizon = Horizon.of(SellWindow.years(1), date(2025, 1, 1), 50.0)
    assert horizon.end_date == date(2026, 1, 1)
    assert horizon.steps == 261
    assert horizon.short is False
