"""Hypothesis properties of `baseline_comparison` (spec 11, Testing Decisions; ticket 11-01)."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.baseline_comparison import SaleInYear, baseline_comparison

EUR = Currency("EUR")
YEAR = 2025
TODAY = date(2026, 11, 26)
SYMBOLS = [SymbolId(UUID(int=i)) for i in range(1, 4)]
# Far below a cent and far above the Decimal context's 28-digit noise.
_TOLERANCE = Decimal("1e-12")

prices = st.decimals(min_value=Decimal("0.01"), max_value=Decimal(1000), places=2)


@st.composite
def sales(draw: st.DrawFn) -> list[SaleInYear]:
    drawn: list[SaleInYear] = []
    for _ in range(draw(st.integers(min_value=0, max_value=8))):
        quantity = draw(st.decimals(min_value=Decimal(1), max_value=Decimal(100), places=0))
        drawn.append(
            SaleInYear(
                day=draw(st.dates(min_value=date(YEAR, 1, 1), max_value=date(YEAR, 12, 31))),
                symbol_id=draw(st.sampled_from(SYMBOLS)),
                quantity=quantity,
                gross_amount=Money(quantity * draw(prices), EUR),
            )
        )
    return drawn


closes_per_symbol = st.dictionaries(
    st.integers(min_value=1, max_value=12), prices.map(lambda d: Money(d, EUR)), max_size=12
)
first_closes = st.fixed_dictionaries({s: closes_per_symbol for s in SYMBOLS})


@given(sales(), first_closes)
def test_the_baseline_sells_each_symbols_actual_total_in_euros(
    year_sales: list[SaleInYear], closes: dict[SymbolId, dict[int, Money]]
) -> None:
    result = baseline_comparison(YEAR, year_sales, closes, today=TODAY)

    if result is None:
        assert year_sales == []
        return
    for symbol in result.symbols:
        actual_total = sum(
            (s.gross_amount.amount for s in year_sales if s.symbol_id == symbol.symbol_id),
            Decimal(0),
        )
        assert symbol.actual_proceeds.amount == actual_total
        if symbol.baseline_months:
            sold = sum((m.amount.amount for m in symbol.baseline_months), Decimal(0))
            # Exact but for the 28-digit division noise: no cent is lost to rounding.
            assert abs(sold - actual_total) <= _TOLERANCE


@given(sales(), first_closes)
def test_the_difference_sign_follows_actual_against_baseline_average(
    year_sales: list[SaleInYear], closes: dict[SymbolId, dict[int, Money]]
) -> None:
    result = baseline_comparison(YEAR, year_sales, closes, today=TODAY)

    for symbol in result.symbols if result is not None else ():
        baseline_average = symbol.baseline_average_price
        difference = symbol.difference
        if baseline_average is None or difference is None:
            continue
        gap = symbol.actual_average_price.amount - baseline_average.amount
        if gap > _TOLERANCE:
            assert difference.amount > 0
        elif gap < -_TOLERANCE:
            assert difference.amount < 0
        else:
            assert abs(difference.amount) < Decimal("0.005")


@given(sales(), first_closes)
def test_the_comparison_is_deterministic(
    year_sales: list[SaleInYear], closes: dict[SymbolId, dict[int, Money]]
) -> None:
    first = baseline_comparison(YEAR, year_sales, closes, today=TODAY)
    again = baseline_comparison(YEAR, list(reversed(year_sales)), closes, today=TODAY)

    assert first == again
