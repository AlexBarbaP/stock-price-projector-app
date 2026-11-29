"""The pure longevity functions (spec 11, Grill Decisions 5-8 and 13; seam 2)."""

from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest

from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.longevity import (
    DailyValue,
    LongevityResult,
    ProjectedLifetime,
    combined_value_series,
    end_year,
    holdings_fingerprint,
    longevity_seed,
)

A = SymbolId(UUID(int=1))
B = SymbolId(UUID(int=2))
EUR = Currency("EUR")
# shasum -a 256 of "<A>:10,<B>:5|10000 EUR|10000|600|2025-01-06", first 16 hex digits.
SEED_A10_B5 = 7891304068359168641
D1, D2, D3 = date(2025, 1, 2), date(2025, 1, 3), date(2025, 1, 6)


def test_combined_series_starts_at_the_latest_first_close_among_held_symbols() -> None:
    holdings = {A: Decimal(10), B: Decimal(5)}
    closes = {
        A: {D1: Decimal(100), D2: Decimal(110), D3: Decimal(121)},
        B: {D2: Decimal(200), D3: Decimal(220)},
    }

    series = combined_value_series(holdings, closes)

    assert series == (DailyValue(D2, Decimal(2100)), DailyValue(D3, Decimal(2310)))


def test_combined_series_keeps_only_days_every_held_symbol_has_a_close() -> None:
    holdings = {A: Decimal(10), B: Decimal(5)}
    closes = {
        A: {D1: Decimal(100), D2: Decimal(110), D3: Decimal(121)},
        B: {D1: Decimal(200), D3: Decimal(220)},
    }

    series = combined_value_series(holdings, closes)

    assert series == (DailyValue(D1, Decimal(2000)), DailyValue(D3, Decimal(2310)))


def test_combined_series_ignores_symbols_no_longer_held() -> None:
    holdings = {A: Decimal("2.5"), B: Decimal(0)}
    closes = {A: {D1: Decimal(100), D2: Decimal(110)}, B: {D2: Decimal(200)}}

    series = combined_value_series(holdings, closes)

    assert series == (DailyValue(D1, Decimal(250)), DailyValue(D2, Decimal(275)))


def test_combined_series_is_empty_without_holdings_or_without_a_held_symbols_closes() -> None:
    assert combined_value_series({}, {A: {D1: Decimal(100)}}) == ()
    assert combined_value_series({A: Decimal(1), B: Decimal(1)}, {A: {D1: Decimal(100)}}) == ()


def _seed(holdings: dict[SymbolId, Decimal], target: str = "10000", last: date = D3) -> int:
    return longevity_seed(
        holdings_fingerprint(holdings), Money(Decimal(target), EUR), 10_000, 600, last
    )


def test_the_seed_is_stable_across_runs() -> None:
    # Pinned once: a change here changes every stored and cached Longevity projection.
    assert _seed({A: Decimal(10), B: Decimal(5)}) == SEED_A10_B5


def test_the_seed_ignores_holding_order_and_trailing_zeros() -> None:
    assert _seed({B: Decimal("5.000"), A: Decimal(10)}) == _seed({A: Decimal(10), B: Decimal(5)})
    assert _seed({A: Decimal(10)}, target="10000.00") == _seed({A: Decimal(10)}, target="10000")


def test_the_seed_changes_with_each_input() -> None:
    base = _seed({A: Decimal(10)})
    assert _seed({A: Decimal(11)}) != base
    assert _seed({B: Decimal(10)}) != base
    assert _seed({A: Decimal(10)}, target="12000") != base
    assert _seed({A: Decimal(10)}, last=D2) != base
    fingerprint = holdings_fingerprint({A: Decimal(10)})
    target = Money(Decimal(10000), EUR)
    assert longevity_seed(fingerprint, target, 5_000, 600, D3) != base
    assert longevity_seed(fingerprint, target, 10_000, 300, D3) != base


def test_the_seed_fits_in_eight_bytes() -> None:
    assert 0 <= _seed({A: Decimal(10)}) < 2**64


HORIZON = 600


def test_percentiles_are_nearest_rank_on_months_paid() -> None:
    # Grill Decision 8: 12, 24, ..., 120 months; 10th percentile element 0, median element 4.
    result = LongevityResult.from_months_paid([120, 12, 108, 24, 96, 36, 84, 48, 72, 60], HORIZON)

    assert result.pessimistic == ProjectedLifetime(months=12, beyond_horizon=False)
    assert result.pessimistic.years == Decimal("1.0")
    assert result.median == ProjectedLifetime(months=60, beyond_horizon=False)
    assert result.median.years == Decimal("5.0")


@pytest.mark.parametrize(
    ("months", "years"),
    [(120, "10.0"), (100, "8.3"), (3, "0.2"), (9, "0.8"), (0, "0.0")],
)
def test_years_lasted_are_months_over_twelve_to_one_decimal_half_even(
    months: int, years: str
) -> None:
    # Grill Decision 13: EUR 100,000 at EUR 10,000 a year pays 120 months, at 12,000 pays 100.
    result = LongevityResult.from_months_paid([months] * 10, HORIZON)

    assert result.median.years == result.pessimistic.years == Decimal(years)
    assert not result.median.beyond_horizon


def test_paths_paying_the_whole_horizon_last_beyond_it() -> None:
    result = LongevityResult.from_months_paid([HORIZON, HORIZON + 1, HORIZON], HORIZON)

    assert result.median == result.pessimistic == ProjectedLifetime(HORIZON, beyond_horizon=True)
    assert result.median.years == Decimal("50.0")


def test_only_the_paths_beyond_the_horizon_are_shown_as_beyond() -> None:
    result = LongevityResult.from_months_paid([12] + [HORIZON] * 9, HORIZON)

    assert result.pessimistic == ProjectedLifetime(12, beyond_horizon=False)
    assert result.median.beyond_horizon


def test_no_holdings_last_zero_years() -> None:
    result = LongevityResult.no_holdings(HORIZON)

    assert result.median.years == result.pessimistic.years == Decimal("0.0")
    assert not result.median.beyond_horizon


@pytest.mark.parametrize(("months_paid", "horizon"), [([], HORIZON), ([-1], HORIZON), ([1], 0)])
def test_a_result_needs_paths_non_negative_months_and_a_horizon(
    months_paid: list[int], horizon: int
) -> None:
    with pytest.raises(InvalidValueError):
        LongevityResult.from_months_paid(months_paid, horizon)


def test_a_lifetime_cannot_exceed_the_horizon() -> None:
    too_long = ProjectedLifetime(HORIZON + 1, beyond_horizon=False)
    ok = ProjectedLifetime(12, beyond_horizon=False)

    with pytest.raises(InvalidValueError):
        LongevityResult(median=too_long, pessimistic=ok, horizon_months=HORIZON)


def test_beyond_horizon_holds_exactly_when_the_months_are_the_horizon() -> None:
    at_horizon = ProjectedLifetime(HORIZON, beyond_horizon=True)
    short = ProjectedLifetime(12, beyond_horizon=False)

    LongevityResult(median=at_horizon, pessimistic=short, horizon_months=HORIZON)
    with pytest.raises(InvalidValueError):
        LongevityResult(
            median=ProjectedLifetime(HORIZON, beyond_horizon=False),
            pessimistic=short,
            horizon_months=HORIZON,
        )
    with pytest.raises(InvalidValueError):
        LongevityResult(
            median=ProjectedLifetime(24, beyond_horizon=True),
            pessimistic=short,
            horizon_months=HORIZON,
        )


@pytest.mark.parametrize(
    ("today", "months", "year"),
    [
        (date(2026, 12, 3), 0, 2026),
        (date(2026, 12, 3), 1, 2027),
        (date(2026, 1, 20), 11, 2026),
        (date(2026, 1, 20), 12, 2027),
        (date(2026, 11, 26), 228, 2045),
    ],
)
def test_the_end_year_counts_months_from_the_current_month(
    today: date, months: int, year: int
) -> None:
    assert end_year(today, months) == year


def test_a_negative_lifetime_has_no_end_year() -> None:
    with pytest.raises(InvalidValueError):
        end_year(date(2026, 1, 1), -1)
