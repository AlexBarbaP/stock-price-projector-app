"""Target prices, valuation score and label thresholds (spec 08, plan shared contract)."""

import pytest

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.valuation import (
    LabelThresholds,
    TargetPrices,
    ValuationLabel,
    ValuationScore,
)


def test_target_prices_accept_a_sorted_triple() -> None:
    targets = TargetPrices(low=90.0, fair=100.0, high=110.0)
    assert (targets.low, targets.fair, targets.high) == (90.0, 100.0, 110.0)


@pytest.mark.parametrize(
    ("low", "fair", "high"),
    [(101.0, 100.0, 110.0), (90.0, 111.0, 110.0), (0.0, 1.0, 2.0), (1.0, 2.0, float("inf"))],
)
def test_target_prices_reject_unsorted_or_non_positive(
    low: float, fair: float, high: float
) -> None:
    with pytest.raises(InvalidValueError):
        TargetPrices(low=low, fair=fair, high=high)


@pytest.mark.parametrize("value", [-100.0, 0.0, 42.5, 100.0])
def test_valuation_score_accepts_the_range(value: float) -> None:
    assert ValuationScore(value).value == value


@pytest.mark.parametrize("value", [100.5, -100.01, float("nan")])
def test_valuation_score_rejects_out_of_range(value: float) -> None:
    with pytest.raises(InvalidValueError):
        ValuationScore(value)


@pytest.mark.parametrize(("raw", "clamped"), [(250.0, 100.0), (-180.0, -100.0), (12.5, 12.5)])
def test_valuation_score_clamp_caps_at_plus_minus_100(raw: float, clamped: float) -> None:
    assert ValuationScore.clamp(raw) == ValuationScore(clamped)


@pytest.mark.parametrize(
    ("score", "label"),
    [
        (34, ValuationLabel.OVERPRICED),
        (33, ValuationLabel.ON_PRICE),
        (0, ValuationLabel.ON_PRICE),
        (-33, ValuationLabel.ON_PRICE),
        (-34, ValuationLabel.UNDERPRICED),
    ],
)
def test_default_label_thresholds_classify(score: int, label: ValuationLabel) -> None:
    assert LabelThresholds().classify(score) is label


def test_default_label_thresholds_are_minus_33_and_33() -> None:
    assert (LabelThresholds().lower, LabelThresholds().upper) == (-33, 33)


@pytest.mark.parametrize(
    ("lower", "upper"), [(10, 33), (-33, -5), (0, 33), (-33, 0), (-100, 33), (-33, 100)]
)
def test_label_thresholds_need_lower_below_zero_below_upper_inside_100(
    lower: int, upper: int
) -> None:
    with pytest.raises(InvalidValueError):
        LabelThresholds(lower=lower, upper=upper)
