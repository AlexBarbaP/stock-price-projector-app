"""Technical indicators: Bollinger bands, RSI and the distance from the 200-day average.

The indicators read the analysis period's closes as of today: today's close (the horizon's
last close) is the newest value, appended when the period ends before the last price date, so
the period sets the lookback and today's price is what is judged. Targets (short windows only)
are the lower / middle / upper Bollinger band on that last day. The score is the mean of three
sub-scores, each capped at +/-100: the 200-day distance (+/-20 % -> +/-100), (%B - 0.5) x 200
and (RSI - 50) x 2.5, with Wilder's RSI.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult, ModelWarning
from app.valuation.domain.price_series import Closes, PriceSeries
from app.valuation.domain.valuation import TargetPrices, ValuationScore

MODEL = ModelId.TECHNICAL
DEFAULT_MIN_POINTS = 200
# The shortest indicator length the settings allow.
MIN_INDICATOR_LENGTH = 2
LONG_WINDOW_REASON = "No targets for windows over 3 months"
DISTANCE_FOR_FULL_SCORE = 0.20
PERCENT_B_SCALE = 200.0
RSI_SCALE = 2.5
NEUTRAL_RSI = 50.0
# Band width below this share of the middle band is rounding noise: the bands have collapsed.
_WIDTH_TOLERANCE = 1e-12


@dataclass(frozen=True, slots=True)
class TechnicalParams:
    bollinger_length: int = 20
    bollinger_width: float = 2.0
    rsi_length: int = 14
    moving_average_length: int = 200

    def __post_init__(self) -> None:
        for name in ("bollinger_length", "rsi_length", "moving_average_length"):
            if getattr(self, name) < 1:
                raise InvalidValueError(f"technical {name} must be >= 1")
        if not math.isfinite(self.bollinger_width) or self.bollinger_width < 0:
            raise InvalidValueError(
                f"technical bollinger_width must be finite and >= 0, got {self.bollinger_width}"
            )

    @property
    def score_floor(self) -> int:
        """Closes the score needs: every indicator's hard floor."""
        return max(self.moving_average_length, self.rsi_length + 1, self.bollinger_length)


@dataclass(frozen=True, slots=True)
class BollingerBands:
    lower: float
    middle: float
    upper: float

    def percent_b(self, close: float) -> float:
        """Where `close` sits in the bands: 0 on the lower, 1 on the upper; 0.5 when collapsed."""
        width = self.upper - self.lower
        if width <= _WIDTH_TOLERANCE * abs(self.middle):
            return 0.5
        return (close - self.lower) / width


def _require_closes(closes: Closes, count: int, what: str) -> None:
    if len(closes) < count:
        raise InvalidValueError(f"{what} needs at least {count} closes, got {len(closes)}")


def bollinger_bands(closes: Closes, length: int, width: float) -> BollingerBands:
    """Bands on the last close: mean of the last `length` closes +/- `width` population sigmas."""
    _require_closes(closes, length, "Bollinger bands")
    recent = closes[-length:]
    middle = float(recent.mean())
    half = width * float(recent.std())
    return BollingerBands(lower=middle - half, middle=middle, upper=middle + half)


def rsi(closes: Closes, length: int) -> float:
    """Wilder's RSI on the last close: first averages simple, then Wilder-smoothed; flat is 50."""
    _require_closes(closes, length + 1, "RSI")
    changes = np.diff(closes)
    gains = np.clip(changes, 0.0, None)
    losses = np.clip(-changes, 0.0, None)
    gain = float(gains[:length].mean())
    loss = float(losses[:length].mean())
    for g, lo in zip(gains[length:], losses[length:], strict=True):
        gain = (gain * (length - 1) + float(g)) / length
        loss = (loss * (length - 1) + float(lo)) / length
    if gain == 0 and loss == 0:
        return NEUTRAL_RSI
    if loss == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + gain / loss)


def moving_average_distance(closes: Closes, length: int) -> float:
    """The last close against the mean of the last `length` closes, minus 1."""
    _require_closes(closes, length, "The moving average")
    return float(closes[-1]) / float(closes[-length:].mean()) - 1.0


def _as_of_today(series: PriceSeries, horizon: Horizon) -> Closes:
    """The period's closes with today's close as the newest value."""
    if series.last_date < horizon.last_date:
        return np.append(series.closes, horizon.last_close)
    closes = series.closes.copy()
    closes[-1] = horizon.last_close
    return closes


def _score(closes: Closes, params: TechnicalParams) -> float:
    distance = moving_average_distance(closes, params.moving_average_length)
    bands = bollinger_bands(closes, params.bollinger_length, params.bollinger_width)
    subscores = (
        distance / DISTANCE_FOR_FULL_SCORE * 100.0,
        (bands.percent_b(float(closes[-1])) - 0.5) * PERCENT_B_SCALE,
        (rsi(closes, params.rsi_length) - NEUTRAL_RSI) * RSI_SCALE,
    )
    capped = [ValuationScore.clamp(s).value for s in subscores]
    return ValuationScore.clamp(sum(capped) / len(capped)).value


def _warnings(have: int, min_points: int, params: TechnicalParams) -> tuple[ModelWarning, ...]:
    """Too few closes; below the score's hard floor the warning names that floor at least."""
    need = max(min_points, params.score_floor) if have < params.score_floor else min_points
    return (ModelWarning.too_few_data(MODEL, have=have, need=need),) if have < need else ()


def run(
    series: PriceSeries,
    horizon: Horizon,
    params: TechnicalParams,
    min_points: int,
    rng: np.random.Generator,
) -> ModelResult:
    """Bollinger targets for short windows and the indicator score; `rng` is unused."""
    del rng
    have = len(series)
    warnings = _warnings(have, min_points, params)
    closes = _as_of_today(series, horizon)
    score = _score(closes, params) if have >= params.score_floor else None
    if not horizon.short:
        return ModelResult.no_value(MODEL, LONG_WINDOW_REASON, score=score, warnings=warnings)
    if have < params.bollinger_length:
        reason = (
            f"The Bollinger bands need at least {params.bollinger_length} closes; "
            f"the period holds {have}."
        )
        return ModelResult.no_value(MODEL, reason, score=score, warnings=warnings)
    bands = bollinger_bands(closes, params.bollinger_length, params.bollinger_width)
    if bands.lower <= 0:
        reason = "The lower Bollinger band is not above zero."
        return ModelResult.no_value(MODEL, reason, score=score, warnings=warnings)
    targets = TargetPrices(low=bands.lower, fair=bands.middle, high=bands.upper)
    return ModelResult(MODEL, targets, score=score, warnings=warnings)
