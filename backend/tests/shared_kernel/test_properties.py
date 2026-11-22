from datetime import date, timedelta
from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel import ISIN, Currency, DateRange, Money
from app.shared_kernel.errors import CurrencyMismatchError, InvalidValueError

EUR, USD, GBP = Currency("EUR"), Currency("USD"), Currency("GBP")
amounts = st.decimals(min_value=Decimal("-1e12"), max_value=Decimal("1e12"), places=6)
currencies = st.sampled_from([EUR, USD, GBP])


@given(amounts, amounts, amounts)
def test_addition_associative_commutative_exact(a, b, c):
    x, y, z = (Money(v, EUR) for v in (a, b, c))
    assert x + y == y + x
    assert (x + y) + z == x + (y + z)
    assert (x + y).amount == a + b  # exact: no precision loss at these magnitudes


@given(amounts, amounts)
def test_add_then_subtract_roundtrips(a, b):
    x, y = Money(a, EUR), Money(b, EUR)
    assert x + y - y == x


@given(amounts, amounts, currencies, currencies)
def test_mixed_currency_always_raises(a, b, c1, c2):
    if c1 == c2:
        return
    with pytest.raises(CurrencyMismatchError):
        Money(a, c1) + Money(b, c2)
    with pytest.raises(CurrencyMismatchError):
        Money(a, c1) - Money(b, c2)


@given(st.dates(), st.dates())
def test_date_range_never_has_start_after_end(a, b):
    try:
        r = DateRange(a, b)
    except InvalidValueError:
        assert a > b
    else:
        assert r.start <= r.end
        assert r.days == (b - a).days + 1


@given(st.dates(max_value=date(9990, 1, 1)), st.integers(min_value=0, max_value=3000))
def test_date_range_contains_matches_bounds(start, length):
    r = DateRange(start, start + timedelta(days=length))
    assert r.contains(start) and r.contains(r.end)
    assert not r.contains(start - timedelta(days=1))


VALID = ["IE00B4L5Y983", "US0378331005", "IE00BK5BQT80", "DE000BAY0017", "GB0002634946"]


@given(st.sampled_from(VALID), st.integers(min_value=1, max_value=9))
def test_isin_wrong_check_digit_always_fails(isin, shift):
    wrong = (int(isin[-1]) + shift) % 10
    with pytest.raises(InvalidValueError):
        ISIN(isin[:-1] + str(wrong))
