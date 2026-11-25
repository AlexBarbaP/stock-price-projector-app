"""Target prices, valuation score, valuation label and label thresholds."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

from app.shared_kernel.errors import InvalidValueError

SCORE_LIMIT = 100.0


@dataclass(frozen=True, slots=True)
class TargetPrices:
    """Low / fair / high price at the end of the sell window; `high` is the suggested limit."""

    low: float
    fair: float
    high: float

    def __post_init__(self) -> None:
        for name, value in (("low", self.low), ("fair", self.fair), ("high", self.high)):
            if not math.isfinite(value) or value <= 0:
                raise InvalidValueError(f"target price {name} must be finite and > 0")
        if not self.low <= self.fair <= self.high:
            raise InvalidValueError("target prices must satisfy low <= fair <= high")


@dataclass(frozen=True, slots=True)
class ValuationScore:
    """Score from -100 (underpriced) to +100 (overpriced), a float inside the domain."""

    value: float

    def __post_init__(self) -> None:
        if not -SCORE_LIMIT <= self.value <= SCORE_LIMIT:  # NaN fails both comparisons
            raise InvalidValueError(f"valuation score must be within -100..100, got {self.value}")

    @classmethod
    def clamp(cls, raw: float) -> ValuationScore:
        """Cap a raw model score at +/-100."""
        if math.isnan(raw):
            raise InvalidValueError("valuation score must be a number")
        return cls(max(-SCORE_LIMIT, min(SCORE_LIMIT, raw)))


class ValuationLabel(StrEnum):
    OVERPRICED = "overpriced"
    ON_PRICE = "on_price"
    UNDERPRICED = "underpriced"


@dataclass(frozen=True, slots=True)
class LabelThresholds:
    """Scores above `upper` are overpriced, below `lower` underpriced, else on price."""

    lower: int = -33
    upper: int = 33

    def __post_init__(self) -> None:
        if not -SCORE_LIMIT < self.lower < 0 < self.upper < SCORE_LIMIT:
            raise InvalidValueError("label thresholds need -100 < lower < 0 < upper < 100")

    def classify(self, score: int) -> ValuationLabel:
        if score > self.upper:
            return ValuationLabel.OVERPRICED
        if score < self.lower:
            return ValuationLabel.UNDERPRICED
        return ValuationLabel.ON_PRICE
