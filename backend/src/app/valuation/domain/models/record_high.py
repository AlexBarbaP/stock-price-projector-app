"""Record high / drawdown model (spec 08, Grill Decisions 3 and 12).

The growth rate g is the CAGR from the period's first to its last close (years = calendar days
/ 365.25). Fair is today's price (the horizon's last close) grown at g over the sell window;
high is the period's record high grown the same way; low is fair x (1 - the median daily
drawdown). A daily drawdown is 1 - close / running maximum since the period start.

The score ranks today's drawdown against the period's: 100 - 200 x F, where F = (days with a
drawdown below today's) / (days with a drawdown below the period's deepest). At a record it is
+100, at (or beyond) the deepest drawdown -100, and +100 when the period never fell.

Today's price can sit above the period's record high when a custom period ends before the last
price date; the record high then counts as today's price, so today's drawdown is 0 and
high >= fair.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning
from app.valuation.domain.price_series import Closes, PriceSeries
from app.valuation.domain.sell_window import DAYS_PER_YEAR
from app.valuation.domain.valuation import TargetPrices, ValuationScore

MODEL = ModelId.RECORD_HIGH
HARD_FLOOR = 2
# Keep e^x well inside the float range so the targets stay finite and above 0.
_LOG_LIMIT = 700.0


@dataclass(frozen=True, slots=True)
class RecordHighParams:
    """No parameters."""


def _score(drawdowns: Closes, today: float) -> float:
    """100 - 200 x F, F = days below today's drawdown / days below the deepest."""
    deepest = float(drawdowns.max())
    if deepest <= 0 or today <= 0:
        return ValuationScore.clamp(100.0).value
    below_today = int(np.count_nonzero(drawdowns < today))
    below_deepest = int(np.count_nonzero(drawdowns < deepest))
    fraction = min(below_today / below_deepest, 1.0)
    return ValuationScore.clamp(100.0 - 200.0 * fraction).value


def _log_growth(series: PriceSeries, horizon: Horizon) -> float:
    """log((1 + g)^t): the period's CAGR compounded over the sell window."""
    years = (series.last_date - series.dates[0]).days / DAYS_PER_YEAR
    log_return = math.log(series.last_close) - math.log(float(series.closes[0]))
    return log_return / years * horizon.years


def run(
    series: PriceSeries,
    horizon: Horizon,
    params: RecordHighParams,
    min_points: int,
    rng: np.random.Generator,
) -> ModelResult:
    """Record high targets and drawdown score; `rng` is unused (the model is deterministic)."""
    del params, rng
    have = len(series)
    warnings = (
        (ModelWarning.too_few_data(MODEL, have=have, need=min_points),) if have < min_points else ()
    )
    if have < HARD_FLOOR:
        reason = (
            f"The record high model needs {HARD_FLOOR} closes or more; the period holds {have}."
        )
        return ModelResult.no_value(MODEL, reason, warnings=warnings)
    drawdowns = 1.0 - series.closes / np.maximum.accumulate(series.closes)
    today = horizon.last_close
    peak = max(float(series.closes.max()), today)
    score = _score(drawdowns, 1.0 - today / peak)
    median = float(np.median(drawdowns))
    log_growth = _log_growth(series, horizon)
    log_low = math.log(today) + log_growth + math.log1p(-median)
    log_high = math.log(peak) + log_growth
    if not -_LOG_LIMIT < log_low <= log_high < _LOG_LIMIT:
        reason = "The growth rate runs out of range by the end of the sell window."
        return ModelResult.no_value(MODEL, reason, score=score, warnings=warnings)
    growth = math.exp(log_growth)
    fair = today * growth
    targets = TargetPrices(low=fair * (1.0 - median), fair=fair, high=peak * growth)
    return ModelResult(MODEL, targets, score=score, warnings=warnings)
