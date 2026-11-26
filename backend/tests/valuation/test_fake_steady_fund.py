"""The e2e provider's `Fake Steady Fund` is never underpriced, whatever day it is (journey 3)."""

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.marketdata.adapters.outbound.fake_provider import (
    FAKE_STEADY_LISTING,
    FakeMarketDataProvider,
)
from app.platform.clock import FixedClock
from app.platform.compute import InlineComputeExecutor
from app.valuation.application.project_symbol import ProjectSymbol
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.valuation import ValuationLabel
from app.valuation.domain.valuation_settings import ValuationSettings
from tests.valuation.series_support import held
from tests.valuation.test_project_symbol import SYMBOL, FakeCache, FakeSettings, FakeSource

# Different weekdays, a weekend, month starts and ends, a leap day.
INLINE = InlineComputeExecutor()
TODAYS = [
    date(2026, 11, 26),
    date(2026, 11, 28),
    date(2026, 1, 1),
    date(2027, 3, 31),
    date(2028, 2, 29),
    date(2029, 7, 15),
    date(2030, 12, 31),
]


@pytest.mark.parametrize("today", TODAYS)
async def test_the_steady_fund_is_never_underpriced(today: date) -> None:
    clock = FixedClock(datetime(today.year, today.month, today.day, 12, tzinfo=UTC))
    bars = await FakeMarketDataProvider(clock).daily_history(
        FAKE_STEADY_LISTING.ticker, date(1970, 1, 1)
    )
    series = PriceSeries.of([b.day for b in bars], [float(b.adjusted_close) for b in bars])
    use_case = ProjectSymbol(
        FakeSource(held(series)), FakeSettings(ValuationSettings()), FakeCache(), clock, INLINE
    )

    for preset in (PeriodPreset.ONE_YEAR, PeriodPreset.THREE_YEARS, PeriodPreset.MAX):
        projection = await use_case.execute(
            SYMBOL, AnalysisPeriod.of(preset), SellWindow.months(1), include_accuracy=False
        )
        assert projection.target_source.label in (
            ValuationLabel.ON_PRICE,
            ValuationLabel.OVERPRICED,
        )


async def test_the_steady_fund_quotes_its_last_close() -> None:
    clock = FixedClock(datetime(2026, 11, 26, 12, tzinfo=UTC))
    provider = FakeMarketDataProvider(clock)

    quote = await provider.quote(FAKE_STEADY_LISTING.ticker)

    bars = await provider.daily_history(FAKE_STEADY_LISTING.ticker, date(1970, 1, 1))
    assert quote.price.amount == bars[-1].adjusted_close == Decimal("100.0000")
