"""Box 3 rates aggregate invariants (seam: the aggregate's public constructor)."""

from decimal import Decimal

import pytest

from app.shared_kernel import Currency, Money
from app.taxation.domain.box3_rates import Box3Rates, InvalidBox3RatesError

EUR = Currency("EUR")


def _rates(**overrides: object) -> Box3Rates:
    args: dict[str, object] = {
        "year": 2026,
        "deemed_return": Decimal("0.0604"),
        "allowance_per_person": Money(Decimal("59357"), EUR),
        "rate": Decimal("0.36"),
        "fiscal_partner": False,
        "owners_allocation": None,
        "latest_year": 2027,
    }
    args.update(overrides)
    return Box3Rates.define(**args)  # type: ignore[arg-type]


def _field(exc: pytest.ExceptionInfo[InvalidBox3RatesError]) -> str:
    return exc.value.field


def test_without_partner_allocation_defaults_to_one() -> None:
    assert _rates().owners_allocation == Decimal(1)


def test_with_partner_allocation_defaults_to_half() -> None:
    assert _rates(fiscal_partner=True).owners_allocation == Decimal("0.5")


def test_with_partner_keeps_given_allocation() -> None:
    assert _rates(fiscal_partner=True, owners_allocation=Decimal("0.3")).owners_allocation == (
        Decimal("0.3")
    )


def test_without_partner_allocation_must_be_one() -> None:
    with pytest.raises(InvalidBox3RatesError) as exc:
        _rates(owners_allocation=Decimal("0.5"))
    assert _field(exc) == "owners_allocation"


def test_without_partner_explicit_one_is_fine() -> None:
    assert _rates(owners_allocation=Decimal(1)).owners_allocation == Decimal(1)


@pytest.mark.parametrize("field", ["deemed_return", "rate"])
@pytest.mark.parametrize("value", ["0", "1"])
def test_boundaries_zero_and_one_are_accepted(field: str, value: str) -> None:
    assert getattr(_rates(**{field: Decimal(value)}), field) == Decimal(value)


@pytest.mark.parametrize("field", ["deemed_return", "rate"])
@pytest.mark.parametrize("value", ["-0.01", "1.01"])
def test_out_of_range_fractions_are_refused(field: str, value: str) -> None:
    with pytest.raises(InvalidBox3RatesError) as exc:
        _rates(**{field: Decimal(value)})
    assert _field(exc) == field


@pytest.mark.parametrize("value", ["-0.01", "1.01"])
def test_out_of_range_allocation_is_refused(value: str) -> None:
    with pytest.raises(InvalidBox3RatesError) as exc:
        _rates(fiscal_partner=True, owners_allocation=Decimal(value))
    assert _field(exc) == "owners_allocation"


def test_allocation_boundaries_with_partner() -> None:
    for value in ("0", "1"):
        assert _rates(fiscal_partner=True, owners_allocation=Decimal(value)).owners_allocation == (
            Decimal(value)
        )


def test_negative_allowance_is_refused() -> None:
    with pytest.raises(InvalidBox3RatesError) as exc:
        _rates(allowance_per_person=Money(Decimal("-0.01"), EUR))
    assert _field(exc) == "allowance_per_person"


def test_zero_allowance_is_accepted() -> None:
    assert _rates(allowance_per_person=Money(Decimal(0), EUR)).allowance_per_person.amount == 0


def test_allowance_must_be_euro() -> None:
    with pytest.raises(InvalidBox3RatesError) as exc:
        _rates(allowance_per_person=Money(Decimal(1), Currency("USD")))
    assert _field(exc) == "allowance_per_person"


@pytest.mark.parametrize(("year", "ok"), [(1999, False), (2000, True), (2027, True), (2028, False)])
def test_year_between_2000_and_next_year(year: int, ok: bool) -> None:
    if ok:
        assert _rates(year=year).year == year
    else:
        with pytest.raises(InvalidBox3RatesError) as exc:
            _rates(year=year)
        assert _field(exc) == "year"


def test_has_no_public_setters() -> None:
    rates = _rates()
    with pytest.raises(AttributeError):
        rates.rate = Decimal("0.5")  # type: ignore[misc]


@pytest.mark.parametrize("field", ["deemed_return", "rate"])
def test_a_fraction_with_more_than_six_decimal_places_is_refused(field: str) -> None:
    with pytest.raises(InvalidBox3RatesError) as exc:
        _rates(**{field: Decimal("0.1234567")})
    assert _field(exc) == field


def test_an_allowance_with_more_than_two_decimal_places_is_refused() -> None:
    with pytest.raises(InvalidBox3RatesError) as exc:
        _rates(allowance_per_person=Money(Decimal("100.005"), EUR))
    assert _field(exc) == "allowance_per_person"


def test_six_decimal_places_and_a_scale_of_two_pass() -> None:
    rates = _rates(deemed_return=Decimal("0.123456"))
    assert rates.deemed_return == Decimal("0.123456")
