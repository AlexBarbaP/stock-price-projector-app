"""ProjectSymbol and SuggestPeriod: read-only use cases (no aggregate changes)."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from zoneinfo import ZoneInfo

import numpy as np

from app.shared_kernel.clock import Clock
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.rounding import from_model_float, round_price
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.errors import InvalidPeriodError
from app.valuation.application.ports.outbound.price_series_source import (
    PriceSeriesSource,
    SymbolSeries,
)
from app.valuation.application.ports.outbound.projection_cache import ProjectionCache
from app.valuation.application.ports.outbound.valuation_settings_repository import (
    ValuationSettingsReader,
)
from app.valuation.application.results import (
    Band,
    ConsensusProjection,
    ModelProjection,
    NoticeView,
    Projection,
    TargetSourceProjection,
    TargetsView,
    WarningView,
)
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset
from app.valuation.domain.consensus import ConsensusResult, consensus
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.models import (
    ModelRunner,
    monte_carlo,
    record_high,
    technical,
    trend_channel,
)
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.projection_cache import ModelCacheKey, parameters_hash
from app.valuation.domain.seed import derive_seed
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.target_source import (
    DefaultModel,
    TargetSourceResult,
    resolve_target_source,
)
from app.valuation.domain.valuation import TargetPrices
from app.valuation.domain.valuation_settings import ValuationSettings

_PROBABILITY_QUANTUM = Decimal("0.0001")


def _price(value: float) -> Decimal:
    return round_price(from_model_float(float(value)))


def _probability(value: float) -> Decimal:
    """A probability to 4 dp, half-even (ADR 0044); not a price, though the places match."""
    return from_model_float(float(value)).quantize(_PROBABILITY_QUANTUM, rounding=ROUND_HALF_EVEN)


def _targets(targets: TargetPrices | None) -> TargetsView | None:
    if targets is None:
        return None
    return TargetsView(_price(targets.low), _price(targets.fair), _price(targets.high))


def _score(score: float | None) -> int | None:
    return None if score is None else round(score)  # round() is half-even


def _model_view(result: ModelResult) -> ModelProjection:
    return ModelProjection(
        model=result.model,
        targets=_targets(result.targets),
        score=_score(result.score),
        no_value_reason=result.no_value_reason,
        warnings=tuple(WarningView(w.kind.value, w.have, w.need, w.text) for w in result.warnings),
        touch_probability=(
            None if result.touch_probability is None else _probability(result.touch_probability)
        ),
    )


def _consensus_view(result: ConsensusResult) -> ConsensusProjection:
    return ConsensusProjection(_targets(result.targets), _score(result.score), result.models_used)


def _source_view(result: TargetSourceResult) -> TargetSourceProjection:
    source = result.source
    return TargetSourceProjection(
        default_model=source.model_id if isinstance(source, DefaultModel) else None,
        targets=_targets(result.targets),
        score=result.score,
        label=result.label,
        notices=tuple(NoticeView(n.kind.value, n.model, n.text) for n in result.notices),
    )


# A stored close counts as of the Session close (glossary), Europe/Amsterdam; marketdata's
# domain is off limits, so the rule is repeated here.
_OWNER_ZONE = ZoneInfo("Europe/Amsterdam")
_SESSION_CLOSE = time(17, 30)


def model_runners(settings: ValuationSettings) -> dict[ModelId, ModelRunner]:
    """The four models with the stored parameters bound, in registry order."""
    p = settings.parameters
    return {
        ModelId.TREND_CHANNEL: lambda s, h, m, r: trend_channel.run(s, h, p.trend_channel, m, r),
        ModelId.MONTE_CARLO: lambda s, h, m, r: monte_carlo.run(s, h, p.monte_carlo, m, r),
        ModelId.RECORD_HIGH: lambda s, h, m, r: record_high.run(s, h, p.record_high, m, r),
        ModelId.TECHNICAL: lambda s, h, m, r: technical.run(s, h, p.technical, m, r),
    }


class ProjectSymbol:
    """Live projection of a Symbol for a period and a sell window."""

    def __init__(
        self,
        prices: PriceSeriesSource,
        settings: ValuationSettingsReader,
        cache: ProjectionCache,
        clock: Clock,
    ) -> None:
        self._prices = prices
        self._settings = settings
        self._cache = cache
        self._clock = clock

    async def execute(
        self, symbol_id: SymbolId, period: AnalysisPeriod | None, window: SellWindow
    ) -> Projection:
        """`period` None means the period the settings suggest for the window.

        Raises `SymbolNotFoundError`, `NoPricesError` and `InvalidPeriodError` (a period
        ending after the last price date or holding no closes)."""
        settings = await self._settings.get()
        held = await self._prices.full_series(symbol_id)
        series = held.series
        period = period or AnalysisPeriod.of(settings.period_rule.suggest(window))
        try:
            resolved = period.resolve(series.dates[0], series.last_date)
        except InvalidValueError as e:
            raise InvalidPeriodError(str(e)) from e
        in_period = series.slice(resolved)
        if in_period is None:
            raise InvalidPeriodError("the analysis period holds no closes")
        return await self._project(symbol_id, period, window, settings, held, resolved, in_period)

    def _data_age(self, last_date: date) -> timedelta:
        """Glossary Data age: now minus the last close counted as of its Session close."""
        as_of = datetime.combine(last_date, _SESSION_CLOSE, tzinfo=_OWNER_ZONE)
        age = self._clock.now() - as_of
        return timedelta(seconds=max(int(age.total_seconds()), 0))

    async def _results(
        self,
        symbol_id: SymbolId,
        period: AnalysisPeriod,
        window: SellWindow,
        settings: ValuationSettings,
        series: PriceSeries,
        in_period: PriceSeries,
        horizon: Horizon,
    ) -> tuple[ModelResult, ...]:
        """The four results: cached ones read in one query, the misses run and written in one."""
        keys = {
            model: ModelCacheKey(
                symbol_id=symbol_id,
                model=model,
                period=str(period),
                window=str(window),
                parameters_hash=parameters_hash(settings, model),
                last_price_date=series.last_date,
            )
            for model in ModelId
        }
        hits = await self._cache.get_many(list(keys.values()))
        rng = np.random.default_rng(derive_seed(symbol_id, period, window, series.last_date))
        fresh: dict[ModelCacheKey, ModelResult] = {}
        results: list[ModelResult] = []
        for model, run in model_runners(settings).items():
            result = hits.get(model)
            if result is None:
                result = run(in_period, horizon, settings.min_points[model], rng)
                fresh[keys[model]] = result
            results.append(result)
        if fresh:
            await self._cache.put_many(fresh)
        return tuple(results)

    async def _project(
        self,
        symbol_id: SymbolId,
        period: AnalysisPeriod,
        window: SellWindow,
        settings: ValuationSettings,
        held: SymbolSeries,
        resolved: DateRange,
        in_period: PriceSeries,
    ) -> Projection:
        series = held.series
        # Models learn from the period but score and project from today's close.
        horizon = Horizon.of(window, series.last_date, series.last_close)
        results = await self._results(
            symbol_id, period, window, settings, series, in_period, horizon
        )
        agreed = consensus(results, settings.weights)
        resolved_source = resolve_target_source(
            results, agreed, settings.target_source, settings.thresholds
        )
        return Projection(
            symbol_id=symbol_id,
            currency=held.currency,
            last_price_date=series.last_date,
            data_age=self._data_age(series.last_date),
            period=resolved,
            period_preset=period.preset,
            window=window,
            window_end=horizon.end_date,
            suggested_period=settings.period_rule.suggest(window),
            models=tuple(_model_view(r) for r in results),
            consensus=_consensus_view(agreed),
            target_source=_source_view(resolved_source),
            thresholds=settings.thresholds,
            history=_history(held, resolved),
            bands=_bands(horizon, results, resolved_source),
        )


def _history(held: SymbolSeries, period: DateRange) -> tuple[tuple[date, Decimal], ...]:
    """The stored Decimal closes dated inside `period`, rounded to 4 dp."""
    return tuple(
        (day, round_price(close))
        for day, close in zip(held.series.dates, held.closes, strict=True)
        if period.contains(day)
    )


def _bands(
    horizon: Horizon,
    results: tuple[ModelResult, ...],
    source: TargetSourceResult,
) -> tuple[Band, ...]:
    start_price = _price(horizon.last_close)
    owners = [(r.model, r.targets) for r in results] + [(None, source.targets)]
    bands: list[Band] = []
    for model, targets in owners:
        view = _targets(targets)
        if view is not None:
            bands.append(
                Band(
                    model,
                    horizon.last_date,
                    horizon.end_date,
                    start_price,
                    view.low,
                    view.fair,
                    view.high,
                )
            )
    return tuple(bands)


class SuggestPeriod:
    """The analysis period the settings' rule suggests for a sell window."""

    def __init__(self, settings: ValuationSettingsReader) -> None:
        self._settings = settings

    async def execute(self, window: SellWindow) -> PeriodPreset:
        return (await self._settings.get()).period_rule.suggest(window)
