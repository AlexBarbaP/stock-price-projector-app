"""WindowValuations: score, label and targets of many Symbols for one sell window, in one batch.

Each Symbol is valued from the period the settings suggest for the window, as a live projection
would. One price query serves the whole batch; the projection cache is not used (a batch of
Symbols would need one cache read per Symbol). The models of the whole batch run in one call of
the compute executor.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

import numpy as np

from app.ports.compute import ComputeExecutor
from app.shared_kernel.currency import Currency
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import from_model_float, round_price
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.ports.outbound.price_series_source import (
    PriceSeriesBatchSource,
    SymbolSeries,
)
from app.valuation.application.ports.outbound.valuation_settings_repository import (
    ValuationSettingsReader,
)
from app.valuation.application.project_symbol import model_runners
from app.valuation.application.results import NoticeView, WindowValuation, WindowValuations
from app.valuation.domain.analysis_period import AnalysisPeriod
from app.valuation.domain.consensus import consensus
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelResult
from app.valuation.domain.seed import derive_seed
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.target_source import resolve_target_source
from app.valuation.domain.valuation import TargetPrices
from app.valuation.domain.valuation_settings import ValuationSettings


def _money(value: float | None, currency: Currency) -> Money | None:
    return None if value is None else Money(round_price(from_model_float(value)), currency)


def value_window(
    symbol_id: SymbolId, held: SymbolSeries, settings: ValuationSettings, window: SellWindow
) -> WindowValuation:
    series = held.series
    preset = settings.period_rule.suggest(window)
    period = AnalysisPeriod.of(preset)
    horizon = Horizon.of(window, series.last_date, series.last_close)
    in_period = series.slice(period.resolve(series.dates[0], series.last_date))
    results: tuple[ModelResult, ...] = ()
    if in_period is not None:
        rng = np.random.default_rng(derive_seed(symbol_id, period, window, series.last_date))
        results = tuple(
            run(in_period, horizon, settings.min_points[model], rng)
            for model, run in model_runners(settings).items()
        )
    agreed = consensus(results, settings.weights)
    resolved = resolve_target_source(
        results,
        agreed,
        settings.target_source,
        settings.thresholds,
        settings.weights,
        period.display(),
    )
    targets: TargetPrices | None = resolved.targets
    return WindowValuation(
        symbol_id=symbol_id,
        period=preset,
        last_price_date=series.last_date,
        window_end=horizon.end_date,
        score=resolved.score,
        label=resolved.label,
        high_target=_money(None if targets is None else targets.high, held.currency),
        low_target=_money(None if targets is None else targets.low, held.currency),
        fair_target=_money(None if targets is None else targets.fair, held.currency),
        notices=tuple(NoticeView(n.kind.value, n.model, n.text) for n in resolved.notices),
    )


def as_of(held: SymbolSeries, day: date) -> SymbolSeries | None:
    """The closes up to and including `day` (a past trading day's view), None when there are
    none."""
    series = held.series.slice(DateRange(date.min, day))
    if series is None:
        return None
    return SymbolSeries(series, held.currency, held.closes[: len(series)])


def value_windows(
    held: Mapping[SymbolId, SymbolSeries], settings: ValuationSettings, window: SellWindow
) -> dict[SymbolId, WindowValuation]:
    return {s: value_window(s, series, settings, window) for s, series in held.items()}


class GetWindowValuations:
    def __init__(
        self,
        prices: PriceSeriesBatchSource,
        settings: ValuationSettingsReader,
        compute: ComputeExecutor,
    ) -> None:
        self._prices = prices
        self._settings = settings
        self._compute = compute

    async def __call__(
        self, symbol_ids: Sequence[SymbolId], window: SellWindow
    ) -> WindowValuations:
        settings = await self._settings.get()
        held = await self._prices.full_series_batch(symbol_ids)
        return WindowValuations(
            items=await self._compute.run(value_windows, held, settings, window),
            thresholds=settings.thresholds,
        )
