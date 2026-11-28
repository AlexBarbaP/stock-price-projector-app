"""ProjectSymbol and SuggestPeriod: read-only use cases (no aggregate changes)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from zoneinfo import ZoneInfo

import numpy as np

from app.ports.compute import ComputeExecutor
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
    AccuracyStatus,
    AccuracyView,
    Band,
    ConsensusProjection,
    ModelProjection,
    NoticeView,
    Projection,
    TargetSourceProjection,
    TargetsView,
    WarningView,
)
from app.valuation.domain.accuracy import (
    AccuracyResult,
    Measured,
    NotApplicable,
    NotEnoughHistory,
)
from app.valuation.domain.accuracy_check import check_accuracy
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
from app.valuation.domain.projection_cache import (
    RESULT_VERSION,
    RESULT_VERSION_WITHOUT_ACCURACY,
    ModelCacheKey,
    parameters_hash,
)
from app.valuation.domain.seed import derive_seed
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.target_source import (
    DefaultModel,
    NoticeKind,
    TargetSourceResult,
    explain_target_source,
    resolve_target_source,
)
from app.valuation.domain.valuation import LabelThresholds, TargetPrices
from app.valuation.domain.valuation_settings import ValuationSettings

_PROBABILITY_QUANTUM = Decimal("0.0001")


def _price(value: float) -> Decimal:
    return round_price(from_model_float(float(value)))


def _ratio_4dp(value: float) -> Decimal:
    """A probability or ratio to 4 dp, half-even (ADR 0044); not a price, though the places
    match."""
    return from_model_float(float(value)).quantize(_PROBABILITY_QUANTUM, rounding=ROUND_HALF_EVEN)


def _targets(targets: TargetPrices | None) -> TargetsView | None:
    if targets is None:
        return None
    return TargetsView(_price(targets.low), _price(targets.fair), _price(targets.high))


def _score(score: float | None) -> int | None:
    return None if score is None else round(score)  # round() is half-even


def _accuracy_view(accuracy: AccuracyResult | None) -> AccuracyView | None:
    match accuracy:
        case None:
            return None
        case Measured():
            return AccuracyView(
                AccuracyStatus.MEASURED,
                hit_rate=_ratio_4dp(accuracy.hit_rate),
                median_error=_ratio_4dp(accuracy.median_error),
                median_abs_error=_ratio_4dp(accuracy.median_abs_error),
                samples=accuracy.samples,
            )
        case NotEnoughHistory():
            return AccuracyView(AccuracyStatus.NOT_ENOUGH_HISTORY, samples=accuracy.samples)
        case NotApplicable():
            return AccuracyView(AccuracyStatus.NOT_APPLICABLE, reason=accuracy.reason)


def _model_view(result: ModelResult, thresholds: LabelThresholds) -> ModelProjection:
    score = _score(result.score)
    return ModelProjection(
        model=result.model,
        targets=_targets(result.targets),
        score=score,
        label=None if score is None else thresholds.classify(score),
        no_value_reason=result.no_value_reason,
        warnings=tuple(WarningView(w.kind.value, w.have, w.need, w.text) for w in result.warnings),
        touch_probability=(
            None if result.touch_probability is None else _ratio_4dp(result.touch_probability)
        ),
        accuracy=_accuracy_view(result.accuracy),
    )


def _consensus_view(result: ConsensusResult) -> ConsensusProjection:
    return ConsensusProjection(_targets(result.targets), _score(result.score), result.models_used)


def _high_vs_last_close(targets: TargetsView | None, last_close: float) -> Decimal | None:
    if targets is None:
        return None
    ratio = targets.high / _price(last_close) - 1
    return ratio.quantize(_PROBABILITY_QUANTUM, rounding=ROUND_HALF_EVEN)


def _source_view(
    result: TargetSourceResult, accuracy: AccuracyResult | None, last_close: float
) -> TargetSourceProjection:
    source = result.source
    targets = _targets(result.targets)
    return TargetSourceProjection(
        high_vs_last_close=_high_vs_last_close(targets, last_close),
        summary=result.summary,
        default_model=source.model_id if isinstance(source, DefaultModel) else None,
        targets=targets,
        score=result.score,
        label=result.label,
        notices=tuple(NoticeView(n.kind.value, n.model, n.text) for n in result.notices),
        accuracy=_accuracy_view(accuracy),
    )


def _own_accuracy_model(source: TargetSourceResult) -> ModelId | None:
    """The default model whose own accuracy the target source shows; None when it shows the
    consensus's (the consensus is the target source, or the default model's targets fell back
    to it)."""
    if not isinstance(source.source, DefaultModel) or any(
        n.kind is NoticeKind.TARGETS_FROM_CONSENSUS for n in source.notices
    ):
        return None
    return source.source.model_id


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


@dataclass(frozen=True, slots=True)
class _Request:
    """What one projection is for."""

    symbol_id: SymbolId
    period: AnalysisPeriod
    window: SellWindow
    settings: ValuationSettings
    include_accuracy: bool


class ProjectSymbol:
    """Live projection of a Symbol for a period and a sell window, with each model's accuracy."""

    def __init__(
        self,
        prices: PriceSeriesSource,
        settings: ValuationSettingsReader,
        cache: ProjectionCache,
        clock: Clock,
        compute: ComputeExecutor,
    ) -> None:
        self._prices = prices
        self._settings = settings
        self._cache = cache
        self._clock = clock
        self._compute = compute

    async def execute(
        self,
        symbol_id: SymbolId,
        period: AnalysisPeriod | None,
        window: SellWindow,
        include_accuracy: bool = True,
    ) -> Projection:
        """`period` None means the period the settings suggest for the window. Without
        `include_accuracy` no accuracy is checked and every accuracy is None.

        Raises `SymbolNotFoundError`, `NoPricesError` and `InvalidPeriodError` (a period
        ending after the last price date or holding no closes)."""
        settings = await self._settings.get()
        held = await self._prices.full_series(symbol_id)
        return await self.project_loaded(
            symbol_id, held, settings, period, window, include_accuracy
        )

    async def project_loaded(
        self,
        symbol_id: SymbolId,
        held: SymbolSeries,
        settings: ValuationSettings,
        period: AnalysisPeriod | None,
        window: SellWindow,
        include_accuracy: bool = True,
    ) -> Projection:
        """`execute` for a caller that has the series and the settings already (a batch such
        as the daily precompute reads them once for many projections)."""
        series = held.series
        period = period or AnalysisPeriod.of(settings.period_rule.suggest(window))
        try:
            resolved = period.resolve(series.dates[0], series.last_date)
        except InvalidValueError as e:
            raise InvalidPeriodError(str(e)) from e
        in_period = series.slice(resolved)
        if in_period is None:
            raise InvalidPeriodError("the analysis period holds no closes")
        request = _Request(symbol_id, period, window, settings, include_accuracy)
        return await self._project(request, held, resolved, in_period)

    def _data_age(self, last_date: date) -> timedelta:
        """Glossary Data age: now minus the last close counted as of its Session close."""
        as_of = datetime.combine(last_date, _SESSION_CLOSE, tzinfo=_OWNER_ZONE)
        age = self._clock.now() - as_of
        return timedelta(seconds=max(int(age.total_seconds()), 0))

    def _keys(self, request: _Request, last_date: date) -> dict[ModelId, ModelCacheKey]:
        version = RESULT_VERSION if request.include_accuracy else RESULT_VERSION_WITHOUT_ACCURACY
        return {
            model: ModelCacheKey(
                symbol_id=request.symbol_id,
                model=model,
                period=str(request.period),
                window=str(request.window),
                parameters_hash=parameters_hash(request.settings, model),
                last_price_date=last_date,
                result_version=version,
            )
            for model in ModelId
        }

    async def _project(
        self,
        request: _Request,
        held: SymbolSeries,
        resolved: DateRange,
        in_period: PriceSeries,
    ) -> Projection:
        series = held.series
        settings = request.settings
        # Models learn from the period but score and project from today's close.
        horizon = Horizon.of(request.window, series.last_date, series.last_close)
        keys = self._keys(request, series.last_date)
        hits = await self._cache.get_many(list(keys.values()))
        computed = await self._compute.run(_compute, request, series, in_period, horizon, hits)
        fresh = computed.fresh
        if fresh:
            await self._cache.put_many({keys[model]: result for model, result in fresh.items()})
        results = tuple(hits.get(model) or fresh[model] for model in ModelId)
        return Projection(
            symbol_id=request.symbol_id,
            currency=held.currency,
            last_price_date=series.last_date,
            data_age=self._data_age(series.last_date),
            period=resolved,
            period_preset=request.period.preset,
            window=request.window,
            window_end=horizon.end_date,
            suggested_period=settings.period_rule.suggest(request.window),
            models=tuple(_model_view(r, settings.thresholds) for r in results),
            consensus=_consensus_view(computed.agreed),
            target_source=_source_view(
                computed.source, computed.source_accuracy, series.last_close
            ),
            thresholds=settings.thresholds,
            history=_history(held, resolved),
            bands=_bands(horizon, results, computed.source),
        )


@dataclass(frozen=True, slots=True)
class _Computed:
    """The model work of one projection: the fresh results (with accuracy when asked), the
    consensus, the target source and its accuracy."""

    fresh: dict[ModelId, ModelResult]
    agreed: ConsensusResult
    source: TargetSourceResult
    source_accuracy: AccuracyResult | None


def _run(
    request: _Request,
    series: PriceSeries,
    in_period: PriceSeries,
    horizon: Horizon,
    models: list[ModelId],
) -> dict[ModelId, ModelResult]:
    """The live results of `models`, sharing one generator in registry order."""
    settings = request.settings
    seed = derive_seed(request.symbol_id, request.period, request.window, series.last_date)
    rng = np.random.default_rng(seed)
    return {
        model: run(in_period, horizon, settings.min_points[model], rng)
        for model, run in model_runners(settings).items()
        if model in models
    }


def _compute(
    request: _Request,
    series: PriceSeries,
    in_period: PriceSeries,
    horizon: Horizon,
    hits: Mapping[ModelId, ModelResult],
) -> _Computed:
    """The pure model work of a projection, for the compute executor: the models the cache
    missed, the consensus and the target source, and the accuracy when asked."""
    settings = request.settings
    missed = [model for model in ModelId if model not in hits]
    fresh = _run(request, series, in_period, horizon, missed)
    live = tuple(hits.get(model) or fresh[model] for model in ModelId)
    agreed = consensus(live, settings.weights)
    source = resolve_target_source(live, agreed, settings.target_source, settings.thresholds)
    source = replace(source, summary=explain_target_source(live, source, settings.weights))
    source_accuracy: AccuracyResult | None = None
    if request.include_accuracy:
        fresh, source_accuracy = _with_accuracy(request, series, fresh, hits, source)
    return _Computed(fresh, agreed, source, source_accuracy)


def _with_accuracy(
    request: _Request,
    series: PriceSeries,
    fresh: dict[ModelId, ModelResult],
    hits: Mapping[ModelId, ModelResult],
    source: TargetSourceResult,
) -> tuple[dict[ModelId, ModelResult], AccuracyResult | None]:
    """The fresh results with their accuracy, and the target source's accuracy.

    Cached results already carry theirs. The historical targets run for the fresh models, and
    for every weighted model when the consensus's accuracy is needed (it is never cached: the
    weights are not in the cache key). The whole series is the input, so every evaluation date
    has its trailing data (spec 09, Grill Decision 8).
    """
    settings = request.settings
    own = _own_accuracy_model(source)
    models = set(fresh)
    if own is None:
        models |= {m for m in ModelId if settings.weights.of(m) > 0}
    if not models:
        return fresh, hits[own].accuracy if own is not None else None
    seed = derive_seed(
        request.symbol_id, request.period, request.window, series.last_date, salt="backtest"
    )
    check = check_accuracy(
        series,
        request.period,
        request.window,
        settings.parameters,
        models,
        np.random.default_rng(seed),
    )
    measured = {m: replace(r, accuracy=check.model_accuracy(m)) for m, r in fresh.items()}
    if own is None:
        return measured, check.consensus_accuracy(settings.weights)
    return measured, (measured.get(own) or hits[own]).accuracy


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
