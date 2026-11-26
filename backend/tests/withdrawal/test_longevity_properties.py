"""Hypothesis properties of the pure longevity functions (spec 11, Testing Decisions)."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.longevity import (
    LongevityResult,
    holdings_fingerprint,
    longevity_seed,
)

EUR = Currency("EUR")
SYMBOLS = [SymbolId(UUID(int=i)) for i in range(1, 6)]

horizons = st.integers(min_value=1, max_value=1_200)


@st.composite
def months_and_horizon(draw: st.DrawFn) -> tuple[list[int], int]:
    horizon = draw(horizons)
    months = draw(st.lists(st.integers(min_value=0, max_value=horizon + 1), min_size=1))
    return months, horizon


@given(months_and_horizon())
def test_the_pessimistic_case_never_outlasts_the_median(case: tuple[list[int], int]) -> None:
    result = LongevityResult.from_months_paid(*case)

    assert result.pessimistic.months <= result.median.months
    assert result.pessimistic.years <= result.median.years


@given(months_and_horizon(), st.data())
def test_the_result_is_deterministic_whatever_the_path_order(
    case: tuple[list[int], int], data: st.DataObject
) -> None:
    months, horizon = case
    shuffled = data.draw(st.permutations(months))

    assert LongevityResult.from_months_paid(shuffled, horizon) == LongevityResult.from_months_paid(
        months, horizon
    )


@given(months_and_horizon(), st.data())
def test_more_months_paid_never_lowers_the_result(
    case: tuple[list[int], int], data: st.DataObject
) -> None:
    months, horizon = case
    more = [m + data.draw(st.integers(min_value=0, max_value=horizon)) for m in months]

    before = LongevityResult.from_months_paid(months, horizon)
    after = LongevityResult.from_months_paid(more, horizon)

    assert after.median.months >= before.median.months
    assert after.pessimistic.months >= before.pessimistic.months
    assert after.median.beyond_horizon >= before.median.beyond_horizon
    assert after.pessimistic.beyond_horizon >= before.pessimistic.beyond_horizon


holdings = st.dictionaries(
    st.sampled_from(SYMBOLS),
    st.decimals(min_value=Decimal(0), max_value=Decimal(10_000), places=6),
)


@given(
    holdings,
    st.decimals(min_value=Decimal(0), max_value=Decimal(10**7), places=2),
    st.integers(min_value=1, max_value=100_000),
    horizons,
    st.dates(min_value=date(2000, 1, 1), max_value=date(2100, 1, 1)),
)
def test_the_same_inputs_give_the_same_seed(
    shares: dict[SymbolId, Decimal], target: Decimal, paths: int, horizon: int, last: date
) -> None:
    def seed() -> int:
        return longevity_seed(
            holdings_fingerprint(dict(shares)), Money(target, EUR), paths, horizon, last
        )

    assert seed() == seed()
    assert 0 <= seed() < 2**64
