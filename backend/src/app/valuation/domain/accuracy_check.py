"""Accuracy check: every model's historical targets on one evaluation plan, scored per model
and for the target source (spec 09, Grill Decisions 7 and 9).

One plan serves all models, so the consensus can be built date by date; each model's own
accuracy then counts only the dates whose trailing data meets that model's hard floor.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

import numpy as np

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.accuracy import (
    AccuracyResult,
    EvaluationPlan,
    HistoricalTargets,
    NotApplicable,
    Values,
    evaluation_plan,
    score_accuracy,
)
from app.valuation.domain.analysis_period import AnalysisPeriod
from app.valuation.domain.consensus import ModelWeights
from app.valuation.domain.historical_targets.monte_carlo import historical_targets_monte_carlo
from app.valuation.domain.historical_targets.record_high import historical_targets_record_high
from app.valuation.domain.historical_targets.technical import historical_targets_technical
from app.valuation.domain.historical_targets.trend_channel import (
    historical_targets_trend_channel,
)
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.valuation_settings import ModelParameters

type HistoricalRunner = Callable[
    [PriceSeries, EvaluationPlan, SellWindow, np.random.Generator],
    HistoricalTargets | NotApplicable,
]
"""`(series, plan, window, rng) -> targets`, a model's parameters bound."""


def historical_runners(parameters: ModelParameters) -> dict[ModelId, HistoricalRunner]:
    """The four historical-target functions with the stored parameters bound, in registry order."""
    p = parameters
    return {
        ModelId.TREND_CHANNEL: lambda s, pl, w, r: historical_targets_trend_channel(
            s, pl, w, p.trend_channel, r
        ),
        ModelId.MONTE_CARLO: lambda s, pl, w, r: historical_targets_monte_carlo(
            s, pl, w, p.monte_carlo, r
        ),
        ModelId.RECORD_HIGH: lambda s, pl, w, r: historical_targets_record_high(
            s, pl, w, p.record_high, r
        ),
        ModelId.TECHNICAL: lambda s, pl, w, r: historical_targets_technical(
            s, pl, w, p.technical, r
        ),
    }


def consensus_historical_targets(
    per_model: Mapping[ModelId, HistoricalTargets], weights: ModelWeights
) -> HistoricalTargets:
    """The consensus's targets on every evaluation date: 08's consensus rule, vectorised.

    Per date, the weighted mean of low / fair / high over the models with weight > 0 that have
    targets on that date (no NaN), the weights re-normalised over them, kept within those
    models' range; NaN where no such model has targets. The score is left out (None): accuracy
    reads only the targets.
    """
    if not per_model:
        raise InvalidValueError("a consensus needs at least one model's historical targets")
    counted = [(float(weights.of(model)), targets) for model, targets in per_model.items()]
    counted = [(weight, targets) for weight, targets in counted if weight > 0]
    length = len(next(iter(per_model.values())))
    if any(len(targets) != length for targets in per_model.values()):
        raise InvalidValueError("historical targets must have one entry per evaluation date")
    if not counted:
        empty = np.full(length, np.nan)
        return HistoricalTargets(high=empty, fair=empty, low=empty)
    stacked = {
        name: np.vstack([getattr(targets, name) for _, targets in counted])
        for name in ("low", "fair", "high")
    }
    present = ~np.any(np.isnan(np.stack(list(stacked.values()))), axis=0)
    weight = np.array([w for w, _ in counted])[:, None] * present
    total = weight.sum(axis=0)
    means: dict[str, Values] = {}
    with np.errstate(invalid="ignore", divide="ignore"):
        for name, values in stacked.items():
            filled = np.where(present, values, 0.0)
            mean = (weight * filled).sum(axis=0) / total
            lowest = np.where(present, values, np.inf).min(axis=0)
            highest = np.where(present, values, -np.inf).max(axis=0)
            means[name] = np.where(total > 0, np.clip(mean, lowest, highest), np.nan)
    return HistoricalTargets(high=means["high"], fair=means["fair"], low=means["low"])


def _from_floor(targets: HistoricalTargets, plan: EvaluationPlan, floor: int) -> HistoricalTargets:
    """`targets` with no high or fair on dates whose trailing data is below `floor` closes."""
    below = plan.indices - plan.trailing_start_index + 1 < floor
    return HistoricalTargets(
        high=np.where(below, np.nan, targets.high),
        fair=np.where(below, np.nan, targets.fair),
        low=targets.low,
        score=targets.score,
    )


@dataclass(frozen=True, slots=True, eq=False)
class AccuracyCheck:
    """The historical targets of some models on one evaluation plan, ready to be scored."""

    series: PriceSeries
    plan: EvaluationPlan
    targets: Mapping[ModelId, HistoricalTargets | NotApplicable]
    parameters: ModelParameters

    def model_accuracy(self, model: ModelId) -> AccuracyResult:
        targets = self._targets_of(model)
        if isinstance(targets, NotApplicable):
            return targets
        floored = _from_floor(targets, self.plan, self.parameters.hard_floor(model))
        return score_accuracy(self.series, self.plan, floored)

    def consensus_accuracy(self, weights: ModelWeights) -> AccuracyResult:
        """The consensus's targets on each date (every model with a weight > 0), scored."""
        weighted = [m for m in ModelId if weights.of(m) > 0]
        per_model = {
            m: t for m in weighted if isinstance(t := self._targets_of(m), HistoricalTargets)
        }
        if not per_model:
            return NotApplicable("No weighted model gives targets for this window")
        return score_accuracy(
            self.series, self.plan, consensus_historical_targets(per_model, weights)
        )

    def _targets_of(self, model: ModelId) -> HistoricalTargets | NotApplicable:
        if model not in self.targets:
            raise InvalidValueError(f"the accuracy check did not run {model.display_name}")
        return self.targets[model]


def check_accuracy(
    series: PriceSeries,
    period: AnalysisPeriod,
    window: SellWindow,
    parameters: ModelParameters,
    models: Iterable[ModelId],
    rng: np.random.Generator,
) -> AccuracyCheck:
    """Run `models`' historical targets over `series` (all data the trailing periods need).

    `rng` is the backtest generator; only Monte Carlo draws from it, so the result of each
    model does not depend on which others run.
    """
    plan = evaluation_plan(series, period, window, hard_floor=1)
    chosen = set(models)
    runners = historical_runners(parameters)
    targets = {m: runners[m](series, plan, window, rng) for m in ModelId if m in chosen}
    return AccuracyCheck(series, plan, targets, parameters)
