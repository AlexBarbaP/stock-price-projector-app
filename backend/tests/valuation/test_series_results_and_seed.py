"""Price series, model result, model warning, model id and seed derivation."""

import math
from datetime import date, timedelta
from uuid import UUID

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.shared_kernel.date_range import DateRange
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.seed import derive_seed
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.valuation import TargetPrices

D1, D2, D3 = date(2026, 11, 18), date(2026, 11, 19), date(2026, 11, 20)


def test_price_series_exposes_last_date_and_close() -> None:
    series = PriceSeries.of((D1, D2, D3), (10.0, 11.0, 12.5))
    assert series.last_date == D3
    assert series.last_close == 12.5
    assert series.closes.dtype == np.float64
    assert len(series) == 3


def test_price_series_closes_are_read_only() -> None:
    series = PriceSeries.of((D1, D2, D3), (10.0, 11.0, 12.5))
    with pytest.raises(ValueError):
        series.closes[0] = 1.0


def test_price_series_does_not_share_the_callers_array() -> None:
    source = np.array([10.0, 11.0, 12.5])
    series = PriceSeries.of((D1, D2, D3), source)
    source[0] = 99.0
    assert series.closes[0] == 10.0


@pytest.mark.parametrize(
    ("dates", "closes"),
    [
        ((), ()),
        ((D2, D1, D3), (10.0, 11.0, 12.0)),
        ((D1, D1, D3), (10.0, 11.0, 12.0)),
        ((D1, D2, D3), (10.0, 0.0, 12.0)),
        ((D1, D2, D3), (10.0, math.nan, 12.0)),
        ((D1, D2, D3), (10.0, -1.0, 12.0)),
        ((D1, D2, D3), (10.0, math.inf, 12.0)),
        ((D1, D2), (10.0, 11.0, 12.0)),
    ],
)
def test_price_series_rejects_bad_input(dates: tuple[date, ...], closes: tuple[float, ...]) -> None:
    with pytest.raises(InvalidValueError):
        PriceSeries.of(dates, closes)


def test_price_series_slice_keeps_the_dates_in_range() -> None:
    series = PriceSeries.of((D1, D2, D3), (10.0, 11.0, 12.5))
    sliced = series.slice(DateRange(D2, date(2026, 12, 31)))
    assert sliced is not None
    assert sliced.dates == (D2, D3)
    assert list(sliced.closes) == [11.0, 12.5]


def test_price_series_slice_with_no_dates_in_range_is_none() -> None:
    series = PriceSeries.of((D1, D2, D3), (10.0, 11.0, 12.5))
    assert series.slice(DateRange(date(2020, 1, 1), date(2020, 12, 31))) is None


def test_model_display_names() -> None:
    assert [m.display_name for m in ModelId] == [
        "Log-linear trend channel",
        "Monte Carlo (GBM)",
        "Record high / drawdown",
        "Technical indicators",
    ]


def test_too_few_data_warning_names_the_model_and_counts() -> None:
    warning = ModelWarning.too_few_data(ModelId.TREND_CHANNEL, have=120, need=250)
    assert (warning.model, warning.have, warning.need) == (ModelId.TREND_CHANNEL, 120, 250)
    assert "Log-linear trend channel" in warning.text
    assert "120" in warning.text
    assert "250" in warning.text


def test_model_result_with_targets_and_score() -> None:
    result = ModelResult(
        model=ModelId.TREND_CHANNEL,
        targets=TargetPrices(90.0, 100.0, 110.0),
        score=-12.5,
    )
    assert result.no_value_reason is None
    assert result.warnings == ()
    assert result.touch_probability is None


def test_model_result_without_targets_needs_a_reason() -> None:
    with pytest.raises(InvalidValueError, match="neither targets nor a no-value reason"):
        ModelResult(model=ModelId.TECHNICAL, targets=None, score=10.0)
    result = ModelResult.no_value(ModelId.TECHNICAL, "window longer than 3 months", score=10.0)
    assert result.targets is None
    assert result.score == 10.0


def test_model_result_with_targets_and_a_reason_is_refused() -> None:
    with pytest.raises(InvalidValueError, match="both targets and a no-value reason"):
        ModelResult(
            model=ModelId.TECHNICAL,
            targets=TargetPrices(1.0, 2.0, 3.0),
            no_value_reason="why",
        )


@pytest.mark.parametrize("score", [100.5, math.nan])
def test_model_result_score_stays_within_plus_minus_100(score: float) -> None:
    with pytest.raises(InvalidValueError):
        ModelResult(model=ModelId.RECORD_HIGH, targets=TargetPrices(1.0, 2.0, 3.0), score=score)


def test_touch_probability_is_a_probability_for_monte_carlo_only() -> None:
    targets = TargetPrices(1.0, 2.0, 3.0)
    ok = ModelResult(model=ModelId.MONTE_CARLO, targets=targets, touch_probability=0.25)
    assert ok.touch_probability == 0.25
    with pytest.raises(InvalidValueError):
        ModelResult(model=ModelId.MONTE_CARLO, targets=targets, touch_probability=1.5)
    with pytest.raises(InvalidValueError):
        ModelResult(model=ModelId.TREND_CHANNEL, targets=targets, touch_probability=0.5)


SYMBOL = SymbolId(UUID("0190a1b2-c3d4-7e5f-8a9b-0c1d2e3f4a5b"))
ONE_YEAR = AnalysisPeriod.of(PeriodPreset.ONE_YEAR)


def test_derive_seed_is_stable() -> None:
    assert derive_seed(SYMBOL, ONE_YEAR, SellWindow.months(1), D3) == 7262614688971643578


@pytest.mark.parametrize(
    "changed",
    [
        (
            SymbolId(UUID("0190a1b2-c3d4-7e5f-8a9b-0c1d2e3f4a5c")),
            ONE_YEAR,
            SellWindow.months(1),
            D3,
        ),
        (SYMBOL, AnalysisPeriod.of(PeriodPreset.MAX), SellWindow.months(1), D3),
        (SYMBOL, ONE_YEAR, SellWindow.weeks(4), D3),
        (SYMBOL, ONE_YEAR, SellWindow.months(1), D2),
    ],
)
def test_derive_seed_changes_with_any_input(
    changed: tuple[SymbolId, AnalysisPeriod, SellWindow, date],
) -> None:
    assert derive_seed(*changed) != 7262614688971643578


def test_derive_seed_salt_changes_it() -> None:
    plain = derive_seed(SYMBOL, ONE_YEAR, SellWindow.months(1), D3)
    salted = derive_seed(SYMBOL, ONE_YEAR, SellWindow.months(1), D3, salt="backtest")
    assert salted != plain
    assert 0 <= salted < 2**64


@given(
    st.lists(st.floats(1e-6, 1e9), min_size=3, max_size=3).map(sorted),
)
def test_target_prices_accept_every_sorted_positive_triple(triple: list[float]) -> None:
    low, fair, high = triple
    assert TargetPrices(low, fair, high).high == high


@given(st.lists(st.floats(0.01, 1e6), min_size=1, max_size=50))
def test_price_series_accepts_any_positive_closes_on_increasing_dates(closes: list[float]) -> None:
    dates = tuple(D1 + timedelta(days=i) for i in range(len(closes)))
    assert PriceSeries.of(dates, closes).last_close == closes[-1]
