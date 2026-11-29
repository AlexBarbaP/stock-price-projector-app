"""`ProjectSymbol` and `SuggestPeriod` with a fake price source, settings and cache."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID

import numpy as np
import pytest

from app.platform.clock import FixedClock
from app.platform.compute import InlineComputeExecutor
from app.shared_kernel.currency import Currency
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.errors import (
    InvalidPeriodError,
    NoPricesError,
    SymbolNotFoundError,
)
from app.valuation.application.ports.outbound.price_series_source import SymbolSeries
from app.valuation.application.project_symbol import ProjectSymbol, SuggestPeriod
from app.valuation.application.results import AccuracyStatus, AccuracyView, Projection, TargetsView
from app.valuation.domain.accuracy import Measured, NotEnoughHistory
from app.valuation.domain.accuracy_check import check_accuracy
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset
from app.valuation.domain.consensus import ModelWeights
from app.valuation.domain.model_result import ModelId, ModelResult, WarningKind
from app.valuation.domain.models.trend_channel import TrendChannelParams
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.projection_cache import ModelCacheKey
from app.valuation.domain.seed import derive_seed
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.target_source import DefaultModel
from app.valuation.domain.valuation import LabelThresholds
from app.valuation.domain.valuation_settings import ValuationSettings
from tests.valuation.counting_runners import CountingRunners
from tests.valuation.series_support import held

INLINE = InlineComputeExecutor()
SYMBOL = SymbolId(UUID("00000000-0000-4000-8000-000000000001"))
START = date(2026, 1, 5)
CLOCK = FixedClock(datetime(2026, 1, 8, 12, tzinfo=UTC))
# Ticket 02's residual example: residuals of exactly +/-0.1 around a flat 100 trend.
RESIDUAL_CLOSES = [100 * math.exp(r) for r in (0.1, -0.1, -0.1, 0.1)]


def _daily(closes: list[float]) -> PriceSeries:
    return PriceSeries.of([START + timedelta(days=i) for i in range(len(closes))], closes)


class FakeSource:
    def __init__(self, series: PriceSeries | SymbolSeries | None) -> None:
        self.series = series
        self.calls = 0

    async def full_series(self, symbol_id: SymbolId) -> SymbolSeries:
        self.calls += 1
        if self.series is None:
            raise NoPricesError
        return self.series if isinstance(self.series, SymbolSeries) else held(self.series)


class FakeSettings:
    def __init__(self, settings: ValuationSettings) -> None:
        self.settings = settings

    async def get(self) -> ValuationSettings:
        return self.settings


class FakeCache:
    def __init__(self) -> None:
        self.stored: dict[ModelCacheKey, ModelResult] = {}
        self.reads = 0
        self.writes = 0

    async def get_many(self, keys: Sequence[ModelCacheKey]) -> Mapping[ModelId, ModelResult]:
        self.reads += 1
        return {k.model: self.stored[k] for k in keys if k in self.stored}

    async def put_many(self, entries: Mapping[ModelCacheKey, ModelResult]) -> int:
        self.writes += 1
        new = [k for k in entries if k not in self.stored]
        self.stored.update(entries)
        return len(new)


def _project(
    series: PriceSeries | None = None,
    settings: ValuationSettings | None = None,
    cache: FakeCache | None = None,
) -> tuple[ProjectSymbol, FakeSource]:
    source = FakeSource(series or _daily(RESIDUAL_CLOSES))
    use_case = ProjectSymbol(
        source, FakeSettings(settings or ValuationSettings()), cache or FakeCache(), CLOCK, INLINE
    )
    return use_case, source


MAX = AnalysisPeriod.of(PeriodPreset.MAX)
ONE_WEEK = SellWindow.weeks(1)


async def test_the_residual_example_comes_back_as_decimal_four_places_with_score_50() -> None:
    use_case, _ = _project()

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    trend = next(m for m in projection.models if m.model is ModelId.TREND_CHANNEL)
    assert trend.targets is not None
    assert trend.targets.low == Decimal("90.4837")
    assert trend.targets.fair == Decimal("100.0000")
    assert trend.targets.high == Decimal("110.5171")
    assert isinstance(trend.targets.high, Decimal)
    assert trend.score == 50


async def test_every_model_is_listed_and_technical_has_no_value_on_four_closes() -> None:
    use_case, _ = _project()

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert [m.model for m in projection.models] == list(ModelId)
    with_value = (ModelId.TREND_CHANNEL, ModelId.MONTE_CARLO, ModelId.RECORD_HIGH)
    assert all(m.targets is not None for m in projection.models if m.model in with_value)
    technical = next(m for m in projection.models if m.model is ModelId.TECHNICAL)
    assert technical.targets is None and technical.score is None
    assert technical.no_value_reason is not None and "Bollinger" in technical.no_value_reason


async def test_the_record_high_model_scores_the_residual_example_at_its_record() -> None:
    use_case, _ = _project()

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    record = next(m for m in projection.models if m.model is ModelId.RECORD_HIGH)
    assert record.targets is not None
    # No growth (first close = last close); median drawdown (1 - e^-0.2) / 2.
    assert record.targets.low == Decimal("100.5004")
    assert record.targets.fair == Decimal("110.5171")
    assert record.targets.high == Decimal("110.5171")
    assert record.score == 100


async def test_the_consensus_averages_the_trend_channel_and_the_record_high() -> None:
    # Monte Carlo weighs 0 here; technical has no value on four closes.
    settings = ValuationSettings(
        weights=ModelWeights(
            {
                ModelId.TREND_CHANNEL: Decimal("33.34"),
                ModelId.MONTE_CARLO: 0,
                ModelId.RECORD_HIGH: Decimal("33.33"),
                ModelId.TECHNICAL: Decimal("33.33"),
            }
        )
    )
    use_case, _ = _project(settings=settings)

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert projection.consensus.models_used == (ModelId.TREND_CHANNEL, ModelId.RECORD_HIGH)
    assert projection.consensus.score == 75
    targets = projection.consensus.targets
    assert targets is not None
    # The equal thirds are 33.34 / 33.33 / 33.33 percent: within 0.001 of the equal-weight means.
    for got, equal in zip(
        (targets.low, targets.fair, targets.high),
        (Decimal("95.4921"), Decimal("105.2585"), Decimal("110.5171")),
        strict=True,
    ):
        assert abs(got - equal) <= Decimal("0.001")
    assert projection.target_source.targets == targets
    assert projection.target_source.score == 75


async def test_monte_carlo_joins_the_consensus_targets_but_not_its_score() -> None:
    use_case, _ = _project()

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert projection.consensus.models_used == (
        ModelId.TREND_CHANNEL,
        ModelId.MONTE_CARLO,
        ModelId.RECORD_HIGH,
    )
    # Scores: trend channel 50, record high 100; Monte Carlo has none.
    assert projection.consensus.score == 75


async def test_a_default_monte_carlo_gives_its_targets_and_the_consensus_score() -> None:
    settings = ValuationSettings(target_source=DefaultModel(ModelId.MONTE_CARLO))
    use_case, _ = _project(settings=settings)

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    monte_carlo = projection.models[1]
    source = projection.target_source
    assert source.default_model is ModelId.MONTE_CARLO
    assert monte_carlo.targets is not None
    assert monte_carlo.score is None
    assert monte_carlo.touch_probability is not None
    assert source.targets == monte_carlo.targets
    assert source.score == 75
    assert [n.kind for n in source.notices] == ["score_from_consensus"]
    assert "Monte Carlo (GBM)" in source.notices[0].text


async def test_the_label_comes_from_the_rounded_score_and_the_thresholds() -> None:
    use_case, _ = _project()

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert projection.target_source.label == "overpriced"


async def test_too_few_data_warnings_surface_per_model() -> None:
    use_case, _ = _project()

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    trend = projection.models[0]
    assert [(w.kind, w.have, w.need) for w in trend.warnings] == [
        (WarningKind.TOO_FEW_DATA.value, 4, 250)
    ]
    assert "250" in trend.warnings[0].text


async def test_bands_cover_each_model_with_targets_and_the_target_source() -> None:
    use_case, _ = _project()

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert [b.model for b in projection.bands] == [
        ModelId.TREND_CHANNEL,
        ModelId.MONTE_CARLO,
        ModelId.RECORD_HIGH,
        None,
    ]
    band = projection.bands[0]
    assert (band.start_date, band.end_date) == (date(2026, 1, 8), date(2026, 1, 15))
    assert projection.window_end == date(2026, 1, 15)
    assert band.start_price == Decimal("110.5171")
    assert (band.low, band.fair, band.high) == (
        Decimal("90.4837"),
        Decimal("100.0000"),
        Decimal("110.5171"),
    )
    assert projection.bands[3].model is None


async def test_history_covers_exactly_the_resolved_period() -> None:
    use_case, _ = _project()
    period = AnalysisPeriod.custom(DateRange(date(2026, 1, 6), date(2026, 1, 7)))

    projection = await use_case.execute(SYMBOL, period, ONE_WEEK)

    assert projection.period == DateRange(date(2026, 1, 6), date(2026, 1, 7))
    assert [d for d, _ in projection.history] == [date(2026, 1, 6), date(2026, 1, 7)]
    assert projection.history[0][1] == Decimal("90.4837")
    assert projection.last_price_date == date(2026, 1, 8)
    assert projection.period_preset is None


async def test_a_custom_period_ending_early_scores_and_labels_the_last_close() -> None:
    # Closes 100..108 on Jan 5-13, today's close 200 on Jan 14; the period ends on the 13th.
    # Scored against its own last close (108) it would read underpriced.
    closes = [100.0 + d for d in range(9)] + [200.0]
    use_case, _ = _project(series=_daily(closes))
    period = AnalysisPeriod.custom(DateRange(START, date(2026, 1, 13)))

    projection = await use_case.execute(SYMBOL, period, ONE_WEEK)

    trend = projection.models[0]
    assert trend.score == 100
    assert projection.target_source.score == 100
    assert projection.target_source.label == "overpriced"
    assert projection.bands[0].start_price == Decimal("200.0000")
    assert projection.bands[0].start_date == date(2026, 1, 14)


async def test_a_preset_period_is_clamped_and_reported() -> None:
    use_case, source = _project()

    projection = await use_case.execute(SYMBOL, AnalysisPeriod.of(PeriodPreset.ONE_YEAR), ONE_WEEK)

    assert projection.period == DateRange(START, date(2026, 1, 8))
    assert projection.period_preset is PeriodPreset.ONE_YEAR
    assert projection.suggested_period is PeriodPreset.ONE_YEAR
    assert projection.window == ONE_WEEK
    assert source.calls == 1


async def test_the_series_is_loaded_once_and_the_data_age_counts_from_the_last_price() -> None:
    use_case, source = _project()

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert source.calls == 1
    assert projection.data_age == timedelta(0)  # the 17:30 close is still ahead at 13:00


async def test_the_data_age_counts_from_the_amsterdam_session_close_in_whole_seconds() -> None:
    # 2026-01-08T23:30Z is 00:30 on the 9th in Amsterdam: 7 hours after the 17:30 close.
    clock = FixedClock(datetime(2026, 1, 8, 23, 30, tzinfo=UTC))
    use_case = ProjectSymbol(
        FakeSource(_daily(RESIDUAL_CLOSES)),
        FakeSettings(ValuationSettings()),
        FakeCache(),
        clock,
        INLINE,
    )

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert projection.data_age == timedelta(hours=7)


async def test_the_same_inputs_twice_give_equal_results() -> None:
    use_case, _ = _project()

    first = await use_case.execute(SYMBOL, MAX, ONE_WEEK)
    second = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert first == second


async def test_a_second_call_with_the_same_inputs_runs_no_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runners = CountingRunners(monkeypatch)
    cache = FakeCache()
    use_case, _ = _project(cache=cache)
    first = await use_case.execute(SYMBOL, MAX, ONE_WEEK)
    assert sorted(runners.ran) == sorted(ModelId)
    runners.ran.clear()

    again = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert runners.ran == []
    assert again == first
    assert cache.reads == 2
    assert cache.writes == 1


async def test_a_new_last_price_date_misses() -> None:
    cache = FakeCache()
    use_case, source = _project(cache=cache)
    await use_case.execute(SYMBOL, MAX, ONE_WEEK)
    stored = len(cache.stored)
    source.series = _daily([*RESIDUAL_CLOSES, 101.0])

    await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert len(cache.stored) == 2 * stored


async def test_a_changed_model_parameter_reruns_only_that_model(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runners = CountingRunners(monkeypatch)
    cache = FakeCache()
    settings = ValuationSettings()
    use_case, _ = _project(settings=settings, cache=cache)
    await use_case.execute(SYMBOL, MAX, ONE_WEEK)
    runners.ran.clear()
    changed = replace(
        settings, parameters=replace(settings.parameters, trend_channel=TrendChannelParams(k=2.0))
    )
    use_case, _ = _project(settings=changed, cache=cache)

    await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert runners.ran == [ModelId.TREND_CHANNEL]


async def test_a_changed_weight_or_threshold_still_hits(monkeypatch: pytest.MonkeyPatch) -> None:
    runners = CountingRunners(monkeypatch)
    cache = FakeCache()
    settings = ValuationSettings()
    use_case, _ = _project(settings=settings, cache=cache)
    await use_case.execute(SYMBOL, MAX, ONE_WEEK)
    runners.ran.clear()
    changed = replace(
        settings,
        weights=ModelWeights(
            {
                ModelId.TECHNICAL: 40,
                ModelId.TREND_CHANNEL: 20,
                ModelId.MONTE_CARLO: 20,
                ModelId.RECORD_HIGH: 20,
            }
        ),
        thresholds=LabelThresholds(lower=-20, upper=20),
    )
    use_case, _ = _project(settings=changed, cache=cache)

    await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert runners.ran == []


async def test_data_age_is_never_served_from_the_cache() -> None:
    cache = FakeCache()
    source = FakeSource(_daily(RESIDUAL_CLOSES))
    settings = FakeSettings(ValuationSettings())
    early = ProjectSymbol(source, settings, cache, CLOCK, INLINE)
    later = ProjectSymbol(
        source, settings, cache, FixedClock(CLOCK.now() + timedelta(hours=5)), INLINE
    )

    first = await early.execute(SYMBOL, MAX, ONE_WEEK)
    second = await later.execute(SYMBOL, MAX, ONE_WEEK)

    # The last close (2026-01-08) counts as of 17:30 Amsterdam; the clocks read 12:00Z and 17:00Z.
    assert first.data_age == timedelta(0)
    assert second.data_age == timedelta(minutes=30)


async def test_a_custom_period_ending_after_the_last_price_date_is_invalid() -> None:
    use_case, _ = _project()
    period = AnalysisPeriod.custom(DateRange(date(2026, 1, 6), date(2026, 1, 9)))

    with pytest.raises(InvalidPeriodError):
        await use_case.execute(SYMBOL, period, ONE_WEEK)


async def test_a_custom_period_without_closes_is_invalid() -> None:
    use_case, _ = _project(series=PriceSeries.of([date(2026, 1, 5), date(2026, 1, 8)], [1.0, 2.0]))
    period = AnalysisPeriod.custom(DateRange(date(2026, 1, 6), date(2026, 1, 7)))

    with pytest.raises(InvalidPeriodError):
        await use_case.execute(SYMBOL, period, ONE_WEEK)


async def test_a_source_error_passes_through() -> None:
    class Missing(FakeSource):
        async def full_series(self, symbol_id: SymbolId) -> SymbolSeries:
            raise SymbolNotFoundError

    use_case = ProjectSymbol(
        Missing(None), FakeSettings(ValuationSettings()), FakeCache(), CLOCK, INLINE
    )

    with pytest.raises(SymbolNotFoundError):
        await use_case.execute(SYMBOL, MAX, ONE_WEEK)


async def test_suggest_period_follows_the_rule() -> None:
    suggest = SuggestPeriod(FakeSettings(ValuationSettings()))

    assert await suggest.execute(SellWindow.months(3)) is PeriodPreset.THREE_YEARS
    assert await suggest.execute(SellWindow.months(1)) is PeriodPreset.ONE_YEAR
    assert await suggest.execute(SellWindow.years(5)) is PeriodPreset.MAX


async def test_the_projection_carries_the_symbols_currency() -> None:
    source = FakeSource(held(_daily(RESIDUAL_CLOSES), Currency("USD")))
    use_case = ProjectSymbol(source, FakeSettings(ValuationSettings()), FakeCache(), CLOCK, INLINE)

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert projection.currency == Currency("USD")


async def test_history_rounds_the_stored_decimal_closes_not_a_float_copy() -> None:
    # 100.123450000000001 is a float tie at 4 dp (100.12345) but above the tie as a Decimal.
    exact = Decimal("100.123450000000001")
    series = _daily([100.0, float(exact), 101.0])
    use_case = ProjectSymbol(
        FakeSource(held(series, closes=(Decimal("100"), exact, Decimal("101")))),
        FakeSettings(ValuationSettings()),
        FakeCache(),
        CLOCK,
        INLINE,
    )

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert projection.history[1][1] == Decimal("100.1235")


async def test_no_period_means_the_period_the_settings_suggest_for_the_window() -> None:
    use_case, _ = _project()

    projection = await use_case.execute(SYMBOL, None, SellWindow.months(3))

    assert projection.period_preset is PeriodPreset.THREE_YEARS
    assert projection.suggested_period is PeriodPreset.THREE_YEARS


def _wobbly_year() -> PriceSeries:
    """300 days rising 0.05 a day with a sine wobble: enough closes for all four models."""
    n = 300
    closes = [100 + 0.05 * i + 3 * math.sin(i / 7) for i in range(n)]
    return PriceSeries.of([START + timedelta(days=i) for i in range(n)], closes)


async def test_all_four_models_join_the_consensus_and_monte_carlo_adds_its_targets() -> None:
    # The seed comes from the Symbol, period, window and last price date, so Monte Carlo's
    # targets are the same on every run and are pinned by value.
    one_month = SellWindow.months(1)
    with_mc, _ = _project(series=_wobbly_year())
    without_mc, _ = _project(
        series=_wobbly_year(),
        settings=ValuationSettings(
            weights=ModelWeights(
                {
                    ModelId.TREND_CHANNEL: Decimal("33.34"),
                    ModelId.MONTE_CARLO: 0,
                    ModelId.RECORD_HIGH: Decimal("33.33"),
                    ModelId.TECHNICAL: Decimal("33.33"),
                }
            )
        ),
    )

    full = await with_mc.execute(SYMBOL, MAX, one_month)
    left_out = await without_mc.execute(SYMBOL, MAX, one_month)

    trend, monte_carlo, record, technical = full.models
    assert [m.model for m in full.models] == list(ModelId)
    assert all(m.targets is not None for m in full.models)
    assert monte_carlo.targets == TargetsView(
        Decimal("111.1415"), Decimal("112.9798"), Decimal("114.8680")
    )
    assert (trend.score, monte_carlo.score, record.score, technical.score) == (-61, None, -62, -29)
    assert full.consensus.models_used == tuple(ModelId)
    # Hand-worked means of the models' targets (fair: 116.3908, 112.9798, 113.3770, 113.4476).
    assert full.consensus.targets == TargetsView(
        Decimal("111.7874"), Decimal("114.0488"), Decimal("117.0410")
    )
    assert left_out.consensus.models_used == (
        ModelId.TREND_CHANNEL,
        ModelId.RECORD_HIGH,
        ModelId.TECHNICAL,
    )
    assert left_out.consensus.targets is not None
    # Thirds are 33.34 / 33.33 / 33.33 percent: within 0.001 of the equal-weight means.
    for got, equal in zip(
        (
            left_out.consensus.targets.low,
            left_out.consensus.targets.fair,
            left_out.consensus.targets.high,
        ),
        (Decimal("112.0027"), Decimal("114.4052"), Decimal("117.7653")),
        strict=True,
    ):
        assert abs(got - equal) <= Decimal("0.001")
    # Monte Carlo gives no score, so the score is the mean of -61, -62 and -29 either way.
    assert full.consensus.score == left_out.consensus.score == -51


# Accuracy (spec 09): per model, for the target source, cached with the model results.


def _wobbly(days: int) -> PriceSeries:
    """`days` daily closes rising 0.05 a day with a sine wobble."""
    closes = [100 + 0.05 * i + 3 * math.sin(i / 7) for i in range(days)]
    return PriceSeries.of([START + timedelta(days=i) for i in range(days)], closes)


def _accuracy_of(projection: Projection, model: ModelId) -> AccuracyView:
    accuracy = next(m for m in projection.models if m.model is model).accuracy
    assert accuracy is not None
    return accuracy


async def test_every_model_with_targets_measures_its_accuracy() -> None:
    use_case, _ = _project(series=_wobbly_year())

    projection = await use_case.execute(SYMBOL, MAX, SellWindow.months(1))

    for model in ModelId:
        accuracy = _accuracy_of(projection, model)
        assert accuracy.status is AccuracyStatus.MEASURED, model
        assert accuracy.samples is not None and accuracy.samples >= 20
        assert accuracy.hit_rate is not None and Decimal(0) <= accuracy.hit_rate <= Decimal(1)
        assert accuracy.median_error is not None and accuracy.median_abs_error is not None
        assert accuracy.median_error.as_tuple().exponent == -4
        assert accuracy.reason is None
    # 300 daily closes from 2026-01-05 to 10-31, Max period, 1-month window: the 269 dates
    # Jan 5 ... Sep 30 have their window end on or before Oct 31. The trend channel needs 3
    # trailing closes (Jan 5 and 6 drop out: 267), technical 200 (Jul 23 ... Sep 30: 70).
    assert _accuracy_of(projection, ModelId.TREND_CHANNEL).samples == 267
    assert _accuracy_of(projection, ModelId.TECHNICAL).samples == 70


async def test_technical_accuracy_is_not_applicable_for_a_one_year_window() -> None:
    use_case, _ = _project(series=_wobbly(800))

    projection = await use_case.execute(SYMBOL, MAX, SellWindow.years(1))

    technical = _accuracy_of(projection, ModelId.TECHNICAL)
    assert technical.status is AccuracyStatus.NOT_APPLICABLE
    assert technical.reason == "No targets for windows over 3 months"
    assert (technical.hit_rate, technical.samples) == (None, None)
    assert _accuracy_of(projection, ModelId.TREND_CHANNEL).status is AccuracyStatus.MEASURED


async def test_a_six_month_period_cannot_test_a_five_year_window() -> None:
    use_case, _ = _project(series=_wobbly(800))

    projection = await use_case.execute(
        SYMBOL, AnalysisPeriod.of(PeriodPreset.SIX_MONTHS), SellWindow.years(5)
    )

    for model in (ModelId.TREND_CHANNEL, ModelId.MONTE_CARLO, ModelId.RECORD_HIGH):
        accuracy = _accuracy_of(projection, model)
        assert accuracy.status is AccuracyStatus.NOT_ENOUGH_HISTORY
        assert accuracy.samples == 0
        assert accuracy.hit_rate is None and accuracy.median_error is None
    source = projection.target_source.accuracy
    assert source is not None and source.status is AccuracyStatus.NOT_ENOUGH_HISTORY


async def test_a_short_sample_reports_its_count() -> None:
    use_case, _ = _project(series=_wobbly(800))

    projection = await use_case.execute(
        SYMBOL, AnalysisPeriod.of(PeriodPreset.SIX_MONTHS), SellWindow.weeks(25)
    )

    # The last close is 2028-03-14; the period starts 2027-09-15. Dates up to 2027-09-21 have
    # their 25-week window (175 days) end on or before it: Sep 15 ... 21, seven dates.
    trend = _accuracy_of(projection, ModelId.TREND_CHANNEL)
    assert (trend.status, trend.samples) == (AccuracyStatus.NOT_ENOUGH_HISTORY, 7)


ONLY_TREND = ModelWeights(
    {
        ModelId.TREND_CHANNEL: 100,
        ModelId.MONTE_CARLO: Decimal("0.0"),
        ModelId.RECORD_HIGH: Decimal("0.0"),
        ModelId.TECHNICAL: Decimal("0.0"),
    }
)


async def test_the_consensus_target_source_measures_the_consensus_targets() -> None:
    # A consensus of the trend channel alone has the trend channel's targets on every date.
    use_case, _ = _project(series=_wobbly_year(), settings=ValuationSettings(weights=ONLY_TREND))

    projection = await use_case.execute(SYMBOL, MAX, SellWindow.months(1))

    source = projection.target_source.accuracy
    assert source is not None and source.status is AccuracyStatus.MEASURED
    assert source == _accuracy_of(projection, ModelId.TREND_CHANNEL)


async def test_the_full_consensus_differs_from_each_model() -> None:
    use_case, _ = _project(series=_wobbly_year())

    projection = await use_case.execute(SYMBOL, MAX, SellWindow.months(1))

    source = projection.target_source.accuracy
    assert source is not None and source.status is AccuracyStatus.MEASURED
    # The consensus has targets once the record high does (2 trailing closes): one more date.
    assert source.samples == 268
    assert all(source != _accuracy_of(projection, m) for m in ModelId)


async def test_a_default_model_target_source_takes_that_models_accuracy() -> None:
    settings = ValuationSettings(target_source=DefaultModel(ModelId.RECORD_HIGH))
    use_case, _ = _project(series=_wobbly_year(), settings=settings)

    projection = await use_case.execute(SYMBOL, MAX, SellWindow.months(1))

    assert projection.target_source.accuracy == _accuracy_of(projection, ModelId.RECORD_HIGH)


async def test_a_default_model_without_targets_takes_the_consensus_accuracy() -> None:
    # Technical gives no targets for a 4-month window: targets, and so accuracy, come from the
    # consensus, here the trend channel alone (technical's weight counts for nothing).
    weights = ModelWeights(
        {
            ModelId.TREND_CHANNEL: 50,
            ModelId.MONTE_CARLO: Decimal("0.0"),
            ModelId.RECORD_HIGH: Decimal("0.0"),
            ModelId.TECHNICAL: 50,
        }
    )
    settings = ValuationSettings(target_source=DefaultModel(ModelId.TECHNICAL), weights=weights)
    use_case, _ = _project(series=_wobbly(600), settings=settings)

    projection = await use_case.execute(SYMBOL, MAX, SellWindow.months(4))

    assert next(n.kind for n in projection.target_source.notices) == "targets_from_consensus"
    assert _accuracy_of(projection, ModelId.TECHNICAL).status is AccuracyStatus.NOT_APPLICABLE
    source = projection.target_source.accuracy
    assert source is not None and source.status is AccuracyStatus.MEASURED
    assert source == _accuracy_of(projection, ModelId.TREND_CHANNEL)


async def test_monte_carlo_accuracy_uses_the_backtest_seed() -> None:
    series = _wobbly_year()
    window = SellWindow.months(1)
    use_case, _ = _project(series=series)

    projection = await use_case.execute(SYMBOL, MAX, window)

    seed = derive_seed(SYMBOL, MAX, window, series.last_date, salt="backtest")
    check = check_accuracy(
        series,
        MAX,
        window,
        ValuationSettings().parameters,
        [ModelId.MONTE_CARLO],
        np.random.default_rng(seed),
    )
    expected = check.model_accuracy(ModelId.MONTE_CARLO)
    assert isinstance(expected, Measured)
    monte_carlo = _accuracy_of(projection, ModelId.MONTE_CARLO)
    assert monte_carlo.samples == expected.samples
    assert monte_carlo.hit_rate == round(Decimal(expected.hit_rate), 4)
    assert monte_carlo.median_error == round(Decimal(expected.median_error), 4)


async def test_identical_inputs_give_identical_accuracy_without_the_cache() -> None:
    first, _ = _project(series=_wobbly_year())
    second, _ = _project(series=_wobbly_year())

    one = await first.execute(SYMBOL, MAX, SellWindow.months(1))
    two = await second.execute(SYMBOL, MAX, SellWindow.months(1))

    assert one.models == two.models
    assert one.target_source == two.target_source


async def test_without_accuracy_nothing_is_measured_and_the_entries_are_kept_apart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runners = CountingRunners(monkeypatch)
    cache = FakeCache()
    use_case, _ = _project(series=_wobbly_year(), cache=cache)

    bare = await use_case.execute(SYMBOL, MAX, SellWindow.months(1), include_accuracy=False)
    assert all(m.accuracy is None for m in bare.models)
    assert bare.target_source.accuracy is None
    runners.ran.clear()

    full = await use_case.execute(SYMBOL, MAX, SellWindow.months(1))

    assert sorted(runners.ran) == sorted(ModelId)
    assert all(m.accuracy is not None for m in full.models)
    assert len({k.result_version for k in cache.stored}) == 2
    assert len(cache.stored) == 2 * len(ModelId)
    runners.ran.clear()
    again = await use_case.execute(SYMBOL, MAX, SellWindow.months(1), include_accuracy=False)
    assert runners.ran == []
    assert again == bare


async def test_cached_accuracy_comes_back_equal(monkeypatch: pytest.MonkeyPatch) -> None:
    runners = CountingRunners(monkeypatch)
    cache = FakeCache()
    use_case, _ = _project(series=_wobbly_year(), cache=cache)
    first = await use_case.execute(SYMBOL, MAX, SellWindow.months(1))
    runners.ran.clear()

    again = await use_case.execute(SYMBOL, MAX, SellWindow.months(1))

    assert runners.ran == []
    assert again == first


async def test_the_accuracy_view_carries_the_applied_minimum_sample_count() -> None:
    cache = FakeCache()
    use_case, _ = _project(series=_wobbly_year(), cache=cache)
    await use_case.execute(SYMBOL, MAX, SellWindow.months(1))
    for key, result in cache.stored.items():
        if key.model is ModelId.TREND_CHANNEL:
            cache.stored[key] = replace(
                result, accuracy=Measured(0.5, 0.01, 0.02, 30, min_samples=12)
            )
        elif key.model is ModelId.RECORD_HIGH:
            cache.stored[key] = replace(result, accuracy=NotEnoughHistory(4, min_samples=9))

    projection = await use_case.execute(SYMBOL, MAX, SellWindow.months(1))

    assert _accuracy_of(projection, ModelId.TREND_CHANNEL).min_samples == 12
    assert _accuracy_of(projection, ModelId.RECORD_HIGH).min_samples == 9
