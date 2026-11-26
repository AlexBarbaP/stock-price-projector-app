"""Log-linear trend channel: log(close) fitted against calendar days by least squares.

Fair is the trend at the window's end date; low / high are fair x e^(-/+ k sigma), where sigma
is the population standard deviation of the log residuals. The score is today's close (the
horizon's last close) against the trend at the last price date, extrapolated when the period
ends earlier, in sigmas, times 50, capped at +/-100.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.models.common import logs_in_range, too_few_data
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.valuation import SCORE_LIMIT, TargetPrices, ValuationScore

MODEL = ModelId.TREND_CHANNEL
HARD_FLOOR = 3
DEFAULT_MIN_POINTS = 250
SCORE_PER_SIGMA = 50.0
# Residual spread below this is rounding noise from an exact fit: the channel has no width.
SIGMA_TOLERANCE = 1e-9


@dataclass(frozen=True, slots=True)
class TrendChannelParams:
    """`k`: channel half-width in sigmas."""

    k: float = 1.0

    def __post_init__(self) -> None:
        if not math.isfinite(self.k) or self.k < 0:
            raise InvalidValueError(f"trend channel k must be finite and >= 0, got {self.k}")


@dataclass(frozen=True, slots=True)
class _Fit:
    intercept: float
    slope: float
    sigma: float

    def log_trend(self, days: int) -> float:
        """The fitted log price `days` calendar days after the period's first date."""
        return self.intercept + self.slope * days


def _fit(series: PriceSeries) -> _Fit:
    dates = np.array(series.dates, dtype="datetime64[D]")
    days = (dates - dates[0]).astype(np.float64)
    logs = np.log(series.closes)
    centred = days - days.mean()
    slope = float(np.dot(centred, logs - logs.mean()) / np.dot(centred, centred))
    intercept = float(logs.mean() - slope * days.mean())
    residuals = logs - (intercept + slope * days)
    sigma = float(residuals.std())
    return _Fit(intercept, slope, 0.0 if sigma < SIGMA_TOLERANCE else sigma)


def _score(fit: _Fit, series: PriceSeries, horizon: Horizon) -> float:
    """Today's close against the trend at the last price date, in sigmas."""
    residual = math.log(horizon.last_close) - fit.log_trend(
        (horizon.last_date - series.dates[0]).days
    )
    if fit.sigma <= 0:
        # An exact fit has no spread: today on the trend scores 0, any real distance is the cap.
        if abs(residual) < SIGMA_TOLERANCE:
            return 0.0
        return math.copysign(SCORE_LIMIT, residual)
    return ValuationScore.clamp(residual / fit.sigma * SCORE_PER_SIGMA).value


def run(
    series: PriceSeries,
    horizon: Horizon,
    params: TrendChannelParams,
    min_points: int,
    rng: np.random.Generator,
) -> ModelResult:
    """Trend channel targets and score; `rng` is unused (the model is deterministic)."""
    del rng
    have = len(series)
    warnings = too_few_data(MODEL, have, min_points)
    if have < HARD_FLOOR:
        reason = f"The trend channel needs at least {HARD_FLOOR} closes; the period holds {have}."
        return ModelResult.no_value(MODEL, reason, warnings=warnings)
    fit = _fit(series)
    score = _score(fit, series, horizon)
    log_fair = fit.log_trend((horizon.end_date - series.dates[0]).days)
    half_width = params.k * fit.sigma
    if not logs_in_range(log_fair - half_width, log_fair + half_width):
        reason = "The trend runs out of range by the end of the sell window."
        return ModelResult.no_value(MODEL, reason, score=score, warnings=warnings)
    fair = math.exp(log_fair)
    targets = TargetPrices(
        low=fair * math.exp(-half_width), fair=fair, high=fair * math.exp(half_width)
    )
    return ModelResult(MODEL, targets, score=score, warnings=warnings)
