"""Test support: a `PriceSeries` held as the price source returns it (Decimal closes, currency)."""

from decimal import Decimal

from app.shared_kernel.currency import Currency
from app.shared_kernel.rounding import from_model_float
from app.valuation.application.ports.outbound.price_series_source import SymbolSeries
from app.valuation.domain.price_series import PriceSeries

EUR = Currency("EUR")


def held(
    series: PriceSeries, currency: Currency = EUR, closes: tuple[Decimal, ...] | None = None
) -> SymbolSeries:
    """`closes` default to the series' floats at their shortest repr."""
    exact = tuple(from_model_float(float(c)) for c in series.closes) if closes is None else closes
    return SymbolSeries(series, currency, exact)
