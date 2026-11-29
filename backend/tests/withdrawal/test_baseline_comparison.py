"""Seam 1: the pure Baseline comparison function (spec 11, Grill Decisions 9-12).

Every expected value below is typed in by hand from Grill Decision 12's worked examples
(year 2025, range October-December).
"""

from datetime import date
from decimal import Decimal
from uuid import UUID

import pytest

from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money, round_percent, round_price
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.baseline_comparison import (
    SaleInYear,
    SymbolBaseline,
    baseline_comparison,
)

EUR = Currency("EUR")
A = SymbolId(UUID("00000000-0000-7000-8000-00000000000a"))
B = SymbolId(UUID("00000000-0000-7000-8000-00000000000b"))
TODAY = date(2026, 11, 26)
OCT, NOV, DEC = 10, 11, 12


def eur(text: str) -> Money:
    return Money(Decimal(text), EUR)


def sale(day: date, symbol: SymbolId, quantity: str, gross: str) -> SaleInYear:
    return SaleInYear(
        day=day, symbol_id=symbol, quantity=Decimal(quantity), gross_amount=eur(gross)
    )


SALES_A = [
    sale(date(2025, 10, 10), A, "10", "1050"),
    sale(date(2025, 11, 4), A, "6", "1050"),
    sale(date(2025, 12, 2), A, "8", "900"),
]
SALE_B = sale(date(2025, 11, 5), B, "12", "1200")
CLOSES_A = {OCT: eur("100"), NOV: eur("200"), DEC: eur("100")}
CLOSES_B = {OCT: eur("100"), NOV: eur("100"), DEC: eur("50")}


def only(symbols: tuple[SymbolBaseline, ...], symbol: SymbolId) -> SymbolBaseline:
    (found,) = [s for s in symbols if s.symbol_id == symbol]
    return found


def test_symbol_a_beats_the_equal_monthly_baseline_by_120_euros() -> None:
    result = baseline_comparison(2025, SALES_A, {A: CLOSES_A}, today=TODAY)

    assert result is not None
    a = only(result.symbols, A)
    assert a.shares_sold == Decimal(24)
    assert a.actual_proceeds == eur("3000")
    assert round_price(a.actual_average_price.amount) == Decimal("125.0000")
    assert a.baseline_average_price is not None
    assert round_price(a.baseline_average_price.amount) == Decimal("120.0000")
    assert a.baseline_proceeds is not None
    assert round_money(a.baseline_proceeds.amount) == Decimal("2880.00")
    assert a.difference is not None
    assert round_money(a.difference.amount) == Decimal("120.00")
    assert a.difference_percent is not None
    assert round_percent(a.difference_percent) == Decimal("4.17")
    assert a.missing_months == ()


def test_the_range_starts_at_the_years_first_sale_month() -> None:
    result = baseline_comparison(2025, [SALE_B], {B: CLOSES_B}, today=TODAY)

    assert result is not None
    assert (result.first_month, result.last_month) == (NOV, DEC)
    b = only(result.symbols, B)
    assert round_price(b.actual_average_price.amount) == Decimal("100.0000")
    # B is the year's only Symbol, so the range is Nov-Dec: 600 + 600 euros at 100 and 50 buy
    # 6 + 12 = 18 shares, so the average is 1,200 / 18.
    assert b.baseline_average_price is not None
    assert round_price(b.baseline_average_price.amount) == Decimal("66.6667")


def test_a_later_selling_symbol_shares_the_years_range_from_the_earlier_one() -> None:
    result = baseline_comparison(2025, [*SALES_A, SALE_B], {A: CLOSES_A, B: CLOSES_B}, today=TODAY)

    assert result is not None
    # B sold only in November, but the year's range starts in A's October sale month.
    b = only(result.symbols, B)
    assert [m.month for m in b.baseline_months] == [OCT, NOV, DEC]


def test_two_symbols_total_420_euros_over_the_baseline() -> None:
    result = baseline_comparison(2025, [*SALES_A, SALE_B], {A: CLOSES_A, B: CLOSES_B}, today=TODAY)

    assert result is not None
    assert (result.first_month, result.last_month) == (OCT, DEC)
    b = only(result.symbols, B)
    assert b.actual_proceeds == eur("1200")
    assert b.baseline_average_price is not None
    assert round_price(b.baseline_average_price.amount) == Decimal("75.0000")
    assert b.baseline_proceeds is not None
    assert round_money(b.baseline_proceeds.amount) == Decimal("900.00")
    assert b.difference is not None
    assert round_money(b.difference.amount) == Decimal("300.00")
    assert b.difference_percent is not None
    assert round_percent(b.difference_percent) == Decimal("33.33")

    assert result.actual_proceeds == eur("4200")
    assert round_money(result.baseline_proceeds.amount) == Decimal("3780.00")
    assert round_money(result.difference.amount) == Decimal("420.00")
    assert result.difference_percent is not None
    assert round_percent(result.difference_percent) == Decimal("11.11")


def test_a_missing_december_close_spreads_b_over_october_and_november_and_flags_it() -> None:
    closes_b = {OCT: eur("100"), NOV: eur("100")}

    result = baseline_comparison(2025, [*SALES_A, SALE_B], {A: CLOSES_A, B: closes_b}, today=TODAY)

    assert result is not None
    b = only(result.symbols, B)
    assert [(m.month, m.amount) for m in b.baseline_months] == [
        (OCT, eur("600")),
        (NOV, eur("600")),
    ]
    assert b.baseline_shares == Decimal(12)
    assert b.baseline_average_price is not None
    assert round_price(b.baseline_average_price.amount) == Decimal("100.0000")
    assert b.difference is not None
    assert round_money(b.difference.amount) == Decimal("0.00")
    assert b.missing_months == (DEC,)
    assert only(result.symbols, A).missing_months == ()


def test_a_year_without_sales_has_no_comparison() -> None:
    assert baseline_comparison(2024, [], {A: CLOSES_A}, today=TODAY) is None


def test_the_current_year_runs_to_the_current_month() -> None:
    sales = [sale(date(2026, 9, 1), A, "10", "1000")]
    closes = {9: eur("100"), 10: eur("100"), 11: eur("100"), 12: eur("100")}

    result = baseline_comparison(2026, sales, {A: closes}, today=TODAY)

    assert result is not None
    assert (result.first_month, result.last_month) == (9, NOV)
    a = only(result.symbols, A)
    assert [m.month for m in a.baseline_months] == [9, 10, NOV]


def test_a_symbol_without_any_close_has_no_baseline_and_stays_out_of_the_totals() -> None:
    result = baseline_comparison(2025, [*SALES_A, SALE_B], {A: CLOSES_A}, today=TODAY)

    assert result is not None
    b = only(result.symbols, B)
    assert b.baseline_average_price is None
    assert b.baseline_proceeds is None
    assert b.difference is None
    assert b.difference_percent is None
    assert b.missing_months == (OCT, NOV, DEC)
    assert result.actual_proceeds == eur("3000")
    assert round_money(result.baseline_proceeds.amount) == Decimal("2880.00")


def test_a_year_whose_symbols_have_no_close_has_no_comparison() -> None:
    result = baseline_comparison(2025, [SALE_B], {A: CLOSES_A}, today=TODAY)

    assert result is not None
    assert result.has_comparison is False


def test_a_year_with_one_compared_symbol_has_a_comparison() -> None:
    result = baseline_comparison(2025, [*SALES_A, SALE_B], {A: CLOSES_A}, today=TODAY)

    assert result is not None
    assert result.has_comparison is True


def test_a_sale_outside_the_year_is_refused() -> None:
    with pytest.raises(InvalidValueError):
        baseline_comparison(2024, SALES_A, {A: CLOSES_A}, today=TODAY)


def test_a_sale_after_today_is_refused() -> None:
    sales = [sale(date(2026, 11, 27), A, "1", "100")]

    with pytest.raises(InvalidValueError):
        baseline_comparison(2026, sales, {A: CLOSES_A}, today=TODAY)
