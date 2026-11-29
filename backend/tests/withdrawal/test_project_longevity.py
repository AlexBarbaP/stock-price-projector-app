"""`ProjectLongevity` (spec 11, Grill Decisions 4-8 and 13; seam 2): fake `PortfolioApi` and
`MarketdataApi`, the real `ValuationApi.simulate_gbm` (through `FakeValuation`). A flat combined
series has zero drift and volatility, so the months paid follow by hand:

- EUR 100,000 at EUR 10,000 a year: EUR 833.33 a month, 120 paid (EUR 0.40 left) -> 10.0 years;
- at EUR 12,000: EUR 1,000 a month, 100 paid -> 8.3 years;
- at EUR 1,000 or EUR 0: never depleted in 600 months -> 50+ years.
"""

from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.platform.clock import FixedClock
from app.platform.compute import InlineComputeExecutor
from app.shared_kernel.currency import Currency
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.money import Money
from app.withdrawal.adapters.inbound.wiring import project_longevity
from app.withdrawal.adapters.outbound.longevity_cache import InProcessLongevityCache
from app.withdrawal.application.longevity_results import LongevityProjection, LongevityStatus
from app.withdrawal.application.project_longevity import ProjectLongevity
from app.withdrawal.domain.longevity import YearlyValues
from app.withdrawal.domain.withdrawal_year import WithdrawalYear
from tests.withdrawal.fakes import A, B, FakeMarketdata, FakePortfolio, FakeValuation, holding

EUR = Currency("EUR")
NOW = datetime(2026, 3, 10, 9, 0, tzinfo=UTC)


def eur(amount: str) -> Money:
    return Money(Decimal(amount), EUR)


class FakeYears:
    def __init__(self, *years: WithdrawalYear) -> None:
        self.years = {y.year: y for y in years}

    async def get(self, year: int) -> WithdrawalYear | None:
        return self.years.get(year)

    async def get_many(self, years: Sequence[int]) -> Mapping[int, WithdrawalYear]:
        return {y: self.years[y] for y in years if y in self.years}


class Harness:
    def __init__(self) -> None:
        self.portfolio = FakePortfolio()
        self.marketdata = FakeMarketdata()
        self.valuation = FakeValuation()
        self.years = FakeYears()
        self.cache = InProcessLongevityCache()
        self.now = NOW

    def use_case(self) -> ProjectLongevity:
        return project_longevity(
            self.years,
            self.portfolio,
            self.marketdata,
            self.valuation,
            FixedClock(self.now),
            self.cache,
            InlineComputeExecutor(),
        )

    def hold_100k(self) -> None:
        """A: 1,000 shares at a flat EUR 100."""
        self.portfolio.rows = [holding(A, "1000", "100000.00")]
        self.marketdata.flat(A, "100")


@pytest.fixture
def h() -> Harness:
    return Harness()


def _years(projection: LongevityProjection) -> tuple[Decimal, Decimal, bool, bool]:
    result = projection.result
    assert result is not None
    return (
        result.median.years,
        result.pessimistic.years,
        result.median.beyond_horizon,
        result.pessimistic.beyond_horizon,
    )


@pytest.mark.parametrize(
    ("target", "years", "beyond"),
    [
        ("10000", Decimal("10.0"), False),
        ("12000", Decimal("8.3"), False),
        ("1000", Decimal("50.0"), True),
        ("0", Decimal("50.0"), True),
    ],
)
async def test_a_flat_portfolio_lasts_the_hand_worked_years(
    h: Harness, target: str, years: Decimal, beyond: bool
) -> None:
    h.hold_100k()

    projection = await h.use_case()(eur(target))

    assert projection.status is LongevityStatus.OK
    assert projection.what_if
    assert projection.target == eur(target)
    assert _years(projection) == (years, years, beyond, beyond)
    assert projection.drift_annual == Decimal(0)
    assert projection.volatility_annual == Decimal(0)
    assert (projection.paths, projection.horizon_months) == (10_000, 600)
    assert projection.pessimistic_percentile == 10
    assert projection.history_start == date(2026, 1, 5)
    assert projection.last_price_date == date(2026, 1, 16)


async def test_no_holdings_last_zero_years_without_a_simulation(h: Harness) -> None:
    h.portfolio.rows = [holding(A, "0", "0.00")]
    h.marketdata.flat(A, "100")

    projection = await h.use_case()(eur("10000"))

    assert projection.status is LongevityStatus.OK
    assert _years(projection) == (Decimal("0.0"), Decimal("0.0"), False, False)
    assert h.valuation.simulations == 0


async def test_without_a_target_the_saved_yearly_target_of_this_year_is_used(h: Harness) -> None:
    h.hold_100k()
    h.years = FakeYears(WithdrawalYear(2026, eur("12000")), WithdrawalYear(2025, eur("10000")))

    projection = await h.use_case()()

    assert not projection.what_if
    assert projection.target == eur("12000")
    assert _years(projection)[0] == Decimal("8.3")


async def test_without_a_target_or_a_saved_one_the_status_is_no_target(h: Harness) -> None:
    h.hold_100k()

    projection = await h.use_case()()

    assert projection.status is LongevityStatus.NO_TARGET
    assert projection.result is None
    assert h.valuation.simulations == 0


async def test_held_symbols_with_fewer_than_three_common_closes_have_no_history(
    h: Harness,
) -> None:
    h.portfolio.rows = [holding(A, "10", "1000.00"), holding(B, "5", "1000.00")]
    h.marketdata.flat(A, "100", days=10)
    h.marketdata.flat(B, "200", days=2)

    projection = await h.use_case()(eur("10000"))

    assert projection.status is LongevityStatus.NO_HISTORY
    assert projection.result is None
    assert h.valuation.simulations == 0


async def test_prices_are_read_once_for_every_held_symbol_over_the_max_period(
    h: Harness,
) -> None:
    h.portfolio.rows = [holding(A, "500", None), holding(B, "250", None)]
    h.marketdata.flat(A, "100")
    h.marketdata.flat(B, "200")

    projection = await h.use_case()(eur("10000"))

    assert h.marketdata.batch_calls == [((A, B), DateRange(date.min, date.max))]
    assert _years(projection)[0] == Decimal("10.0")


async def test_the_same_inputs_give_the_same_result_from_the_cache(h: Harness) -> None:
    h.hold_100k()
    use_case = h.use_case()

    first = await use_case(eur("12000"))
    second = await use_case(eur("12000"))

    assert second == first
    assert h.valuation.simulations == 1


async def test_the_holdings_value_assumed_is_the_last_combined_value(h: Harness) -> None:
    h.portfolio.rows = [holding(A, "1000", "100000.00")]
    h.marketdata.closes[A] = {
        date(2026, 1, 5): Decimal(90),
        date(2026, 1, 6): Decimal(95),
        date(2026, 1, 7): Decimal("101.5"),
    }

    projection = await h.use_case()(eur("12000"))

    assert projection.holdings_value == eur("101500.00")
    assert projection.monthly_withdrawal == eur("1000.00")
    assert projection.yearly_values[0].p50 == Decimal(101500)


async def test_a_cached_projection_is_dated_by_the_day_it_is_answered_on(h: Harness) -> None:
    h.hold_100k()
    await h.use_case()(eur("12000"))
    h.now = datetime(2027, 1, 4, 9, 0, tzinfo=UTC)

    later = await h.use_case()(eur("12000"))

    assert h.valuation.simulations == 1
    assert later.today == date(2027, 1, 4)
    assert later.result is not None
    # 100 months from January 2027 run out in May 2035.
    assert later.until_year(later.result.median) == 2035
    assert later.calendar_year(later.yearly_values[0]) == 2027


async def test_a_new_target_gives_a_new_result(h: Harness) -> None:
    h.hold_100k()
    use_case = h.use_case()

    await use_case(eur("10000"))
    changed = await use_case(eur("12000"))

    assert _years(changed)[0] == Decimal("8.3")
    assert h.valuation.simulations == 2


async def test_changed_holdings_give_a_new_result(h: Harness) -> None:
    h.hold_100k()
    use_case = h.use_case()
    await use_case(eur("10000"))

    h.portfolio.rows = [holding(A, "1200", "120000.00")]
    changed = await use_case(eur("10000"))

    # EUR 120,000 at EUR 833.33 a month: 144 paid -> 12.0 years.
    assert _years(changed)[0] == Decimal("12.0")
    assert h.valuation.simulations == 2


async def test_a_volatile_series_repeats_for_the_same_inputs_without_the_cache(
    h: Harness,
) -> None:
    h.portfolio.rows = [holding(A, "1000", None)]
    h.marketdata.closes[A] = {
        date(2026, 1, 5): Decimal(100),
        date(2026, 1, 6): Decimal(104),
        date(2026, 1, 7): Decimal(99),
        date(2026, 1, 8): Decimal(103),
        date(2026, 1, 9): Decimal(101),
    }

    first = await h.use_case()(eur("10000"))
    h.cache = InProcessLongevityCache()
    second = await h.use_case()(eur("10000"))

    assert second == first
    result = first.result
    assert result is not None
    assert result.pessimistic.months <= result.median.months
    assert first.volatility_annual is not None and first.volatility_annual > 0
    assert h.valuation.simulations == 2


async def test_a_cache_hit_reads_no_price_history(h: Harness) -> None:
    h.hold_100k()
    use_case = h.use_case()
    await use_case(eur("12000"))

    await use_case(eur("12000"))

    assert len(h.marketdata.batch_calls) == 1
    assert h.marketdata.stamp_calls == 2


async def test_a_backfill_without_a_new_day_misses_the_cache(h: Harness) -> None:
    h.hold_100k()
    use_case = h.use_case()
    first = await use_case(eur("12000"))
    assert first.history_start == date(2026, 1, 5)

    # An older stretch of history arrives; the last price date is unchanged.
    h.marketdata.closes[A][date(2025, 12, 1)] = Decimal(100)
    second = await use_case(eur("12000"))

    assert second.history_start == date(2025, 12, 1)
    assert h.valuation.simulations == 2


async def test_a_new_last_price_date_misses_the_cache(h: Harness) -> None:
    h.hold_100k()
    use_case = h.use_case()
    await use_case(eur("12000"))

    h.marketdata.closes[A][date(2026, 1, 19)] = Decimal(100)
    second = await use_case(eur("12000"))

    assert second.last_price_date == date(2026, 1, 19)
    assert h.valuation.simulations == 2


async def test_a_symbol_without_closes_has_no_history_and_reads_nothing_more(
    h: Harness,
) -> None:
    h.portfolio.rows = [holding(A, "10", "1000.00"), holding(B, "5", "1000.00")]
    h.marketdata.flat(A, "100")

    projection = await h.use_case()(eur("10000"))

    assert projection.status is LongevityStatus.NO_HISTORY
    assert h.marketdata.batch_calls == []


def _projection_with_medians(*medians: str) -> LongevityProjection:
    return LongevityProjection(
        status=LongevityStatus.OK,
        target=eur("12000"),
        what_if=False,
        today=date(2026, 10, 1),
        yearly_values=tuple(
            YearlyValues(years=i, p10=Decimal(0), p50=Decimal(m), p90=Decimal(m) + 100)
            for i, m in enumerate(medians)
        ),
    )


def test_the_median_zero_year_is_the_first_year_the_rounded_median_is_zero() -> None:
    projection = _projection_with_medians("5000", "2000", "0.004", "0")

    assert projection.median_zero_year() == 2028


def test_there_is_no_median_zero_year_while_the_median_stays_positive() -> None:
    assert _projection_with_medians("5000", "2000").median_zero_year() is None
    assert _projection_with_medians().median_zero_year() is None
