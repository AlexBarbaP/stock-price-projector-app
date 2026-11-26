"""Test support for the P1 timing test: a seeded 30-year fake series and a timed `ProjectSymbol`.

Specs 09 and 11 extend the timing check through these helpers: `fake_daily_series()` for the
input, `time_call()` for any further timed call, `time_projection()` for `ProjectSymbol` and
`record_timing()` to print the duration in the test-run summary.

Timing on a loaded machine (several worktrees running checks at once): the best of
`ATTEMPTS` runs absorbs warm-up; when even the best is over budget, up to `EXTRA_ATTEMPTS`
more runs are taken before giving up, so one busy moment does not fail the gate.
"""

from __future__ import annotations

import time
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import numpy as np

from app.platform.clock import FixedClock
from app.platform.compute import ThreadComputeExecutor
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.ports.outbound.price_series_source import SymbolSeries
from app.valuation.application.project_symbol import ProjectSymbol, model_runners
from app.valuation.application.results import Projection
from app.valuation.domain.analysis_period import AnalysisPeriod, PeriodPreset
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.projection_cache import ModelCacheKey
from app.valuation.domain.seed import derive_seed
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.valuation_settings import ValuationSettings
from tests.support.timings import report
from tests.valuation.series_support import held

P1_BUDGET_SECONDS = 1.0
ATTEMPTS = 3
EXTRA_ATTEMPTS = 4
MAX_PERIOD = AnalysisPeriod.of(PeriodPreset.MAX)
LONGEST_WINDOW = SellWindow.years(5)

TIMING_SYMBOL = SymbolId(UUID("00000000-0000-4000-8000-0000000000f1"))
SERIES_END = date(2025, 12, 31)
_CLOCK = FixedClock(datetime(2026, 1, 2, 12, tzinfo=UTC))


def fake_daily_series(years: int = 30, seed: int = 8) -> PriceSeries:
    """A seeded GBM-like fake: one close per weekday over `years` years up to `SERIES_END`."""
    start = SERIES_END - timedelta(days=years * 365 + years // 4)
    days = [start + timedelta(days=i) for i in range((SERIES_END - start).days + 1)]
    weekdays = [d for d in days if d.weekday() < 5]
    rng = np.random.default_rng(seed)
    log_returns = rng.normal(0.07 / 252, 0.18 / np.sqrt(252), len(weekdays))
    return PriceSeries.of(weekdays, 50.0 * np.exp(np.cumsum(log_returns)))


class _Prices:
    def __init__(self, series: PriceSeries) -> None:
        self._series = series

    async def full_series(self, symbol_id: SymbolId) -> SymbolSeries:
        return held(self._series)


class _Settings:
    def __init__(self, settings: ValuationSettings) -> None:
        self._settings = settings

    async def get(self) -> ValuationSettings:
        return self._settings


class _ColdCache:
    """Always misses, so every timed call runs all four models."""

    async def get_many(self, keys: Sequence[ModelCacheKey]) -> Mapping[ModelId, ModelResult]:
        return {}

    async def put_many(self, entries: Mapping[ModelCacheKey, ModelResult]) -> int:
        return 0


async def time_call[T](call: Callable[[], Awaitable[T]], budget: float) -> tuple[T, float]:
    """Best wall-clock time of `ATTEMPTS` runs, extended by `EXTRA_ATTEMPTS` while over budget."""
    best = float("inf")
    result: T | None = None
    for attempt in range(ATTEMPTS + EXTRA_ATTEMPTS):
        if attempt >= ATTEMPTS and best < budget:
            break
        started = time.perf_counter()
        result = await call()
        best = min(best, time.perf_counter() - started)
    assert result is not None
    return result, best


@dataclass(frozen=True)
class ProjectionTiming:
    projection: Projection
    best_seconds: float
    model_seconds: Mapping[ModelId, float]

    @property
    def slowest_model(self) -> ModelId:
        return max(self.model_seconds, key=lambda m: self.model_seconds[m])

    def failure_message(self) -> str:
        per_model = ", ".join(f"{m.value} {s:.3f} s" for m, s in self.model_seconds.items())
        return (
            f"projection took {self.best_seconds:.3f} s (budget {P1_BUDGET_SECONDS:.2f} s); "
            f"slowest model: {self.slowest_model.value} ({per_model})"
        )


def _model_seconds(
    series: PriceSeries, period: AnalysisPeriod, window: SellWindow, settings: ValuationSettings
) -> dict[ModelId, float]:
    """Each model on its own (best of `ATTEMPTS`), as `ProjectSymbol` runs it: names the slowest."""
    in_period = series.slice(period.resolve(series.dates[0], series.last_date))
    assert in_period is not None
    horizon = Horizon.of(window, series.last_date, series.last_close)
    rng = np.random.default_rng(derive_seed(TIMING_SYMBOL, period, window, series.last_date))
    seconds: dict[ModelId, float] = {}
    for model, run in model_runners(settings).items():
        best = float("inf")
        for _ in range(ATTEMPTS):
            started = time.perf_counter()
            run(in_period, horizon, settings.min_points[model], rng)
            best = min(best, time.perf_counter() - started)
        seconds[model] = best
    return seconds


async def time_projection(
    series: PriceSeries,
    period: AnalysisPeriod,
    window: SellWindow,
    settings: ValuationSettings | None = None,
) -> ProjectionTiming:
    """`ProjectSymbol` with in-memory fakes and a cache that always misses, timed."""
    chosen = settings or ValuationSettings()
    use_case = ProjectSymbol(
        _Prices(series), _Settings(chosen), _ColdCache(), _CLOCK, ThreadComputeExecutor()
    )
    projection, best = await time_call(
        lambda: use_case.execute(TIMING_SYMBOL, period, window), P1_BUDGET_SECONDS
    )
    return ProjectionTiming(projection, best, _model_seconds(series, period, window, chosen))


def record_timing(label: str, timing: ProjectionTiming) -> None:
    report(label, timing.best_seconds, P1_BUDGET_SECONDS)
