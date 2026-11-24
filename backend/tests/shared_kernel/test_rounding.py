from decimal import Decimal

import pytest

from app.shared_kernel import rounding


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2.675", "2.68"),  # tie, preceding digit 7 odd -> up to even 8
        ("2.665", "2.66"),  # tie, preceding digit 6 even -> stays
        ("0.125", "0.12"),  # tie, 2 even -> stays
        ("0.135", "0.14"),  # tie, 3 odd -> up
        ("-2.665", "-2.66"),
        ("1.004", "1.00"),
        ("1.006", "1.01"),
    ],
)
def test_money_rounds_half_even_to_two_dp(raw: str, expected: str):
    assert rounding.round_money(Decimal(raw)) == Decimal(expected)
    assert rounding.round_money(Decimal(raw)).as_tuple().exponent == -2


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1.23455", "1.2346"), ("1.23445", "1.2344"), ("10", "10.0000")],
)
def test_price_rounds_half_even_to_four_dp(raw: str, expected: str):
    assert rounding.round_price(Decimal(raw)) == Decimal(expected)
    assert str(rounding.round_price(Decimal(raw))) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1.2345675", "1.234568"), ("1.2345665", "1.234566"), ("3", "3.000000")],
)
def test_quantity_rounds_half_even_to_six_dp(raw: str, expected: str):
    assert str(rounding.round_quantity(Decimal(raw))) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("12.345", "12.34"), ("12.355", "12.36"), ("-3.335", "-3.34"), ("7", "7.00")],
)
def test_percent_rounds_half_even_to_two_dp(raw: str, expected: str):
    assert str(rounding.round_percent(Decimal(raw))) == expected


def test_scales_are_documented_constants():
    assert (rounding.MONEY_DP, rounding.PRICE_DP, rounding.QUANTITY_DP) == (2, 4, 6)
    assert rounding.PERCENT_DP == 2


def test_from_model_float_uses_shortest_repr_not_binary_expansion():
    assert rounding.from_model_float(0.1) == Decimal("0.1")
    assert rounding.from_model_float(2.675) == Decimal("2.675")
    assert rounding.from_model_float(-1.5) == Decimal("-1.5")


def test_from_model_float_then_round_money():
    # float 2.675 is really 2.67499999...; via repr it is the tie 2.675 -> 2.68
    assert rounding.round_money(rounding.from_model_float(2.675)) == Decimal("2.68")


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_from_model_float_rejects_non_finite(bad: float):
    with pytest.raises(ValueError):
        rounding.from_model_float(bad)


def test_from_model_float_rejects_non_float():
    with pytest.raises(TypeError):
        rounding.from_model_float(Decimal(1))  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        rounding.from_model_float(1)  # type: ignore[arg-type]
