"""Seam 1: the pure `next_year_preview` function (spec 15). Expected values are typed by hand."""

from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.withdrawal.domain.next_year_preview import NextYearStatus, next_year_preview

EUR = Currency("EUR")


def eur(amount: str) -> Money:
    return Money(Decimal(amount), EUR)


def amounts(target: str, previous: str | None = None, own: bool = True) -> list[Decimal]:
    preview = next_year_preview(
        2027, eur(target) if own else None, None if previous is None else eur(previous)
    )
    return [m.amount.amount for m in preview.months]


def test_twelve_thousand_is_twelve_times_one_thousand():
    preview = next_year_preview(2027, eur("12000"), None)

    assert preview.status is NextYearStatus.OK
    assert preview.year == 2027
    assert preview.target == eur("12000")
    assert preview.target_year == 2027
    assert [m.month for m in preview.months] == [f"2027-{n:02d}" for n in range(1, 13)]
    assert amounts("12000") == [Decimal("1000")] * 12
    assert preview.total == eur("12000")


def test_ten_thousand_leaves_the_extra_cents_to_december():
    assert amounts("10000") == [Decimal("833.33")] * 11 + [Decimal("833.37")]


def test_a_zero_target_is_a_target_of_twelve_zeros():
    preview = next_year_preview(2027, eur("0"), eur("5000"))

    assert preview.status is NextYearStatus.OK
    assert amounts("0", "5000") == [Decimal("0")] * 12
    assert preview.total == eur("0")


def test_a_missing_target_takes_the_year_before_and_says_so():
    preview = next_year_preview(2027, None, eur("12000"))

    assert preview.status is NextYearStatus.PREFILLED
    assert preview.target == eur("12000")
    assert preview.target_year == 2026
    assert amounts("12000", "12000", own=False) == [Decimal("1000")] * 12


def test_neither_target_is_no_target_with_no_months():
    preview = next_year_preview(2027, None, None)

    assert preview.status is NextYearStatus.NO_TARGET
    assert preview.target is None
    assert preview.target_year is None
    assert preview.months == ()
    assert preview.total == eur("0")


@given(st.decimals(min_value=0, max_value=Decimal("10000000"), places=2))
def test_months_are_even_nonnegative_and_add_up_to_the_target(target: Decimal):
    preview = next_year_preview(2027, Money(target, EUR), None)

    values = [m.amount.amount for m in preview.months]
    assert len(values) == 12
    assert all(v >= 0 for v in values)
    assert len(set(values[:11])) == 1
    assert sum(values, Decimal(0)) == target
    assert preview.total.amount == target


def test_a_month_rounds_to_the_nearest_cent():
    assert amounts("8") == [Decimal("0.67")] * 11 + [Decimal("0.63")]


def test_a_target_of_seven_cents_floors_the_months_and_december_takes_the_rest():
    assert amounts("0.07") == [Decimal("0.00")] * 11 + [Decimal("0.07")]


def test_a_target_of_forty_two_cents_floors_the_months_and_december_takes_the_rest():
    assert amounts("0.42") == [Decimal("0.03")] * 11 + [Decimal("0.09")]


def test_the_monthly_amount_rounds_half_to_even_not_half_up():
    # 12.30 / 12 = 1.025 exactly: half-even gives 1.02, half-up would give 1.03 and December 0.97.
    assert amounts("12.30") == [Decimal("1.02")] * 11 + [Decimal("1.08")]
