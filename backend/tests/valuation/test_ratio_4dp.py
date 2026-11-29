"""`ratio_4dp`: ratios and probabilities at 4 dp, half-even (ADR 0044)."""

from decimal import Decimal

import pytest

from app.valuation.application.results import ratio_4dp


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0.12345, "0.1234"),  # a tie goes to the even digit, down
        (0.12355, "0.1236"),  # a tie goes to the even digit, up
        (2 / 3, "0.6667"),  # rounding down would give 0.6666
        (0.5, "0.5000"),
    ],
)
def test_ratio_4dp_rounds_half_even(value: float, expected: str) -> None:
    assert ratio_4dp(value) == Decimal(expected)
