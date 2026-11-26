"""Invariants of the Withdrawal year and Withdrawal settings aggregates."""

from decimal import Decimal

import pytest

from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.withdrawal.domain.portfolio_label import ValuationScaling
from app.withdrawal.domain.withdrawal_settings import WithdrawalSettings
from app.withdrawal.domain.withdrawal_year import YEAR_CURRENCY, WithdrawalYear


def test_a_negative_target_is_rejected():
    with pytest.raises(InvalidValueError):
        WithdrawalYear(2026, Money(Decimal(-1), YEAR_CURRENCY))


def test_a_target_outside_euro_is_rejected():
    with pytest.raises(InvalidValueError):
        WithdrawalYear(2026, Money(Decimal(1), Currency("USD")))


def test_a_new_year_counts_dividends_by_default():
    assert WithdrawalYear(2026, Money(Decimal(1), YEAR_CURRENCY)).dividends_count is True


def test_the_defaults_are_the_agreed_multipliers():
    s = WithdrawalSettings().scaling
    assert (s.overpriced, s.on_price, s.underpriced) == (Decimal("1.5"), Decimal("0.75"), 0)


@pytest.mark.parametrize(
    "bad", [Decimal("-0.01"), Decimal("3.01"), Decimal("1.234"), Decimal("NaN")]
)
def test_a_multiplier_outside_the_range_is_rejected(bad: Decimal):
    with pytest.raises(InvalidValueError):
        WithdrawalSettings().rescale(ValuationScaling(bad, Decimal(1), Decimal(0)))


def test_a_target_with_more_than_two_decimals_is_rejected():
    with pytest.raises(InvalidValueError):
        WithdrawalYear(2026, Money(Decimal("10.001"), YEAR_CURRENCY))
