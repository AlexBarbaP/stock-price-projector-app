"""ProjectSymbol and SuggestPeriod: read-only use cases (no aggregate changes)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import numpy as np

from app.shared_kernel.clock import Clock
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.rounding import from_model_float, round_price
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.ports.outbound.price_series_source import PriceSeriesSource
from app.valuation.application.ports.outbound.projection_cache import ProjectionCache
from app.valuation.application.ports.outbound.valuation_settings_repository import (
    ValuationSettingsRepository,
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
from app.valuation.domain.model_result import ModelResult
from app.valuation.domain.models import REGISTRY
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.seed import derive_seed
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.target_source import (
    DefaultModel,
    TargetSourceResult,
    resolve_target_source,
)
from app.valuation.domain.valuation import TargetPrices
from app.valuation.domain.valuation_settings import ValuationSettings


def _price(value: float) -> Decimal:
    return round_price(from_model_float(float(value)))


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
            None if result.touch_probability is None else _price(result.touch_probability)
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


class ProjectSymbol:
    """Live projection of a Symbol for a period and a sell window."""

    def __init__(
        self,
        prices: PriceSeriesSource,
        settings: ValuationSettingsRepository,
        cache: ProjectionCache,
        clock: Clock,
    ) -> None:
        self._prices = prices
        self._settings = settings
        self._cache = cache
        self._clock = clock

    async def execute(
        self, symbol_id: SymbolId, period: AnalysisPeriod, window: SellWindow
    ) -> Projection:
        """Raises `SymbolNotFoundError`, `NoPricesError` and `InvalidValueError` (a period
        ending after the last price date or holding no closes)."""
        settings = await self._settings.get()
        series = await self._prices.full_series(symbol_id)
        resolved = period.resolve(series.dates[0], series.last_date)
        in_period = series.slice(resolved)
        if in_period is None:
            raise InvalidValueError("the analysis period holds no closes")
        key = f"{symbol_id}|{period}|{window}|{series.last_date.isoformat()}|{settings!r}"
        if (cached := await self._cache.get(key)) is not None:
            return cached
        projection = self._project(symbol_id, period, window, settings, series, resolved, in_period)
        await self._cache.put(key, projection)
        return projection

    def _project(
        self,
        symbol_id: SymbolId,
        period: AnalysisPeriod,
        window: SellWindow,
        settings: ValuationSettings,
        series: PriceSeries,
        resolved: DateRange,
        in_period: PriceSeries,
    ) -> Projection:
        horizon = Horizon.of(window, series.last_date)
        rng = np.random.default_rng(derive_seed(symbol_id, period, window, series.last_date))
        results = tuple(
            run(in_period, horizon, settings.min_points[model], rng)
            for model, run in REGISTRY.items()
        )
        agreed = consensus(results, settings.weights)
        resolved_source = resolve_target_source(
            results, agreed, settings.target_source, settings.thresholds
        )
        return Projection(
            symbol_id=symbol_id,
            last_price_date=series.last_date,
            data_age=timedelta(days=(self._clock.today() - series.last_date).days),
            period=resolved,
            period_preset=period.preset,
            window=window,
            window_end=horizon.end_date,
            suggested_period=settings.period_rule.suggest(window),
            models=tuple(_model_view(r) for r in results),
            consensus=_consensus_view(agreed),
            target_source=_source_view(resolved_source),
            history=tuple(
                (day, _price(float(close)))
                for day, close in zip(in_period.dates, in_period.closes, strict=True)
            ),
            bands=_bands(series, horizon, results, resolved_source),
        )


def _bands(
    series: PriceSeries,
    horizon: Horizon,
    results: tuple[ModelResult, ...],
    source: TargetSourceResult,
) -> tuple[Band, ...]:
    start_price = _price(series.last_close)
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

    def __init__(self, settings: ValuationSettingsRepository) -> None:
        self._settings = settings

    async def execute(self, window: SellWindow) -> PeriodPreset:
        return (await self._settings.get()).period_rule.suggest(window)
