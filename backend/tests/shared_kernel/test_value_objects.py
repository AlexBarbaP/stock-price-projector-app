# These tests feed int/str/float to Money on purpose, to prove the constructor coerces or
# rejects them at runtime. The annotated type is the strict Decimal contract.
# pyright: reportArgumentType=false
from dataclasses import FrozenInstanceError
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import pytest

from app.shared_kernel import (
    ISIN,
    Clock,
    Currency,
    DateRange,
    DomainError,
    Money,
    SymbolId,
)
from app.shared_kernel.errors import CurrencyMismatchError, InvalidValueError

EUR = Currency("EUR")
USD = Currency("USD")


# --- Currency -------------------------------------------------------------


@pytest.mark.parametrize("code", ["EUR", "USD", "GBP", "CHF", "JPY", "SEK", "CAD"])
def test_currency_accepts_active_iso_codes(code: str):
    assert Currency(code).code == code


@pytest.mark.parametrize("code", ["eur", "EU", "EURO", "XXZ", "", "E1R", "DEM", "FRF"])
def test_currency_rejects_unknown_or_malformed(code: str):
    with pytest.raises(InvalidValueError):
        Currency(code)


def test_currency_rejects_non_str():
    with pytest.raises(InvalidValueError):
        Currency(978)  # type: ignore[arg-type]


def test_currency_is_immutable_and_hashable():
    with pytest.raises(FrozenInstanceError):
        EUR.code = "USD"  # type: ignore[misc]
    assert {EUR, Currency("EUR")} == {EUR}


# --- Money ----------------------------------------------------------------


def test_money_accepts_decimal_int_str():
    assert Money(Decimal("1.50"), EUR).amount == Decimal("1.5")
    assert Money(3, EUR).amount == Decimal(3)
    assert Money("0.10", EUR).amount == Decimal("0.1")


@pytest.mark.parametrize("bad", [0.1, 1.0, True])
def test_money_rejects_float_and_bool(bad: object):
    with pytest.raises(TypeError):
        Money(bad, EUR)


@pytest.mark.parametrize("bad", ["abc", "", "NaN", "Infinity"])
def test_money_rejects_non_finite_or_garbage(bad: object):
    with pytest.raises(InvalidValueError):
        Money(bad, EUR)


def test_money_rejects_non_decimal_non_finite_decimal():
    with pytest.raises(InvalidValueError):
        Money(Decimal("NaN"), EUR)


def test_money_requires_currency():
    with pytest.raises(TypeError):
        Money(1, "EUR")  # type: ignore[arg-type]


def test_money_addition_is_exact():
    # 0.1 + 0.2 == 0.3 exactly, unlike binary floats
    assert Money("0.1", EUR) + Money("0.2", EUR) == Money("0.3", EUR)


def test_money_subtract_negate_compare():
    a, b = Money("5.00", EUR), Money("3.25", EUR)
    assert a - b == Money("1.75", EUR)
    assert -a == Money("-5", EUR)
    assert b < a and a > b and b <= Money("3.25", EUR) and a >= Money("5", EUR)
    assert not (a < b)


def test_money_multiplies_by_scalar_decimal_or_int():
    assert Money("2.50", EUR) * 3 == Money("7.50", EUR)
    assert Money("2.50", EUR) * Decimal("0.5") == Money("1.25", EUR)
    assert 3 * Money("2.50", EUR) == Money("7.50", EUR)


def test_money_rejects_float_scalar():
    with pytest.raises(TypeError):
        Money("2", EUR) * 0.5  # type: ignore[operator]


def test_money_mixed_currency_refused():
    with pytest.raises(CurrencyMismatchError):
        _ = Money(1, EUR) + Money(1, USD)
    with pytest.raises(CurrencyMismatchError):
        _ = Money(1, EUR) - Money(1, USD)
    with pytest.raises(CurrencyMismatchError):
        _ = Money(1, EUR) < Money(1, USD)


def test_money_equality_across_currencies_is_false_not_error():
    assert Money(1, EUR) != Money(1, USD)


def test_money_is_immutable():
    with pytest.raises(FrozenInstanceError):
        Money(1, EUR).amount = Decimal(2)  # type: ignore[misc]


def test_money_zero():
    assert Money.zero(EUR) == Money(0, EUR)


def test_money_has_no_float_conversion():
    with pytest.raises(TypeError):
        float(Money(1, EUR))  # type: ignore[arg-type]


# --- ISIN -----------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [
        "IE00B4L5Y983",  # iShares Core MSCI World
        "US0378331005",  # Apple
        "IE00BK5BQT80",  # Vanguard FTSE All-World
        "DE000BAY0017",  # Bayer
        "GB0002634946",  # BAE Systems
    ],
)
def test_isin_accepts_real_isins(value: str):
    assert ISIN(value).value == value


@pytest.mark.parametrize(
    "value",
    [
        "IE00B4L5Y984",  # bad check digit
        "US0378331006",
        "IE00BK5BQT81",
        "IE00B4L5Y98",  # 11 chars
        "IE00B4L5Y9833",  # 13 chars
        "ie00b4l5y983",  # lowercase
        "1E00B4L5Y983",  # country not letters
        "IE00B4L5Y98X",  # check char not digit
        "",
    ],
)
def test_isin_rejects_invalid(value: str):
    with pytest.raises(InvalidValueError):
        ISIN(value)


def test_isin_country_property():
    assert ISIN("US0378331005").country == "US"


# --- SymbolId -------------------------------------------------------------


def test_symbol_id_wraps_uuid_and_is_value_equal():
    u = UUID("01a203f8-a4a0-73f0-bc83-5d4d7822172b")
    assert SymbolId(u) == SymbolId(u)
    assert SymbolId(u).value == u
    assert str(SymbolId(u)) == str(u)


def test_symbol_id_rejects_non_uuid():
    with pytest.raises(InvalidValueError):
        SymbolId("not-a-uuid")  # type: ignore[arg-type]


def test_symbol_id_parse_from_string():
    assert SymbolId.parse("01a203f8-a4a0-73f0-bc83-5d4d7822172b").value == UUID(
        "01a203f8-a4a0-73f0-bc83-5d4d7822172b"
    )
    with pytest.raises(InvalidValueError):
        SymbolId.parse("nope")


# --- DateRange ------------------------------------------------------------


def test_date_range_inclusive_contains_and_days():
    r = DateRange(date(2024, 1, 30), date(2024, 2, 2))
    assert r.days == 4  # 30, 31 Jan, 1, 2 Feb
    assert r.contains(date(2024, 1, 30)) and r.contains(date(2024, 2, 2))
    assert not r.contains(date(2024, 1, 29)) and not r.contains(date(2024, 2, 3))


def test_date_range_single_day():
    d = date(2024, 2, 29)
    assert DateRange(d, d).days == 1


def test_date_range_rejects_start_after_end():
    with pytest.raises(InvalidValueError):
        DateRange(date(2024, 2, 2), date(2024, 2, 1))


def test_date_range_rejects_datetimes_and_non_dates():
    with pytest.raises(InvalidValueError):
        DateRange(datetime(2024, 1, 1), datetime(2024, 1, 2))  # type: ignore[arg-type]
    with pytest.raises(InvalidValueError):
        DateRange("2024-01-01", date(2024, 1, 2))  # type: ignore[arg-type]


# --- Errors / Clock ---------------------------------------------------------


def test_errors_share_domain_base():
    assert issubclass(InvalidValueError, DomainError)
    assert issubclass(CurrencyMismatchError, DomainError)


def test_clock_is_a_structural_port():
    class Fixed:
        def now(self) -> datetime:
            return datetime(2024, 1, 1, tzinfo=UTC)

        def today(self) -> date:
            return date(2024, 1, 1)

    c: Clock = Fixed()
    assert c.today() == date(2024, 1, 1)
    assert c.now().utcoffset() == timedelta(0)
