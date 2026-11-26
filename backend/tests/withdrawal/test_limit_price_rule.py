"""Seam 2 of spec 12 ticket 05: which Suggested sales reached their limit price (hand-worked)."""

from decimal import Decimal
from uuid import UUID

import pytest

from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.limit_price import LimitHit, limit_hits, limit_price_reached
from app.withdrawal.domain.plan import SuggestedSale

EUR = Currency("EUR")
A = SymbolId(UUID(int=0xA))
B = SymbolId(UUID(int=0xB))


def eur(text: str) -> Money:
    return Money(Decimal(text), EUR)


def sale(symbol: SymbolId, limit: str) -> SuggestedSale:
    return SuggestedSale(symbol, Decimal(3), eur(limit))


@pytest.mark.parametrize(
    ("close", "limit", "expected"),
    [
        ("99.9999", "100.00", False),  # below by a hair
        ("100.0000", "100.00", True),  # equal counts
        ("100.0001", "100.00", True),  # above
        ("0.3000", "0.30", True),  # a float would say 0.1 + 0.2 != 0.3; Decimal is exact
    ],
)
def test_a_limit_price_is_reached_when_the_close_is_at_or_above_it(
    close: str, limit: str, expected: bool
) -> None:
    assert limit_price_reached(eur(close), eur(limit)) is expected


def test_only_suggested_sales_with_a_close_at_or_above_the_limit_are_hits() -> None:
    sales = [sale(A, "100.00"), sale(B, "50.00")]
    closes = {A: eur("100.00"), B: eur("49.9900")}

    assert limit_hits(sales, closes) == [LimitHit(A, eur("100.00"), eur("100.00"))]


def test_a_month_with_no_suggested_sale_has_no_hit() -> None:
    assert limit_hits([], {A: eur("1000.00")}) == []


def test_a_sale_without_a_close_is_no_hit() -> None:
    assert limit_hits([sale(A, "100.00")], {}) == []


def test_a_close_in_another_currency_is_no_hit() -> None:
    usd = Money(Decimal("500.00"), Currency("USD"))

    assert limit_hits([sale(A, "100.00")], {A: usd}) == []
