"""Portfolio label and Valuation scaling (spec 10, Grill Decisions 1 and 2).

The withdrawal domain keeps its own copy of the label vocabulary so it imports no other module;
the use case maps `valuation`'s published `ValuationLabel` and `LabelThresholds` onto these.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal
from enum import StrEnum

from app.shared_kernel.errors import InvalidValueError

SCORE_LIMIT = 100
MULTIPLIER_MAX = Decimal(3)
MULTIPLIER_DP = 2


class ValuationLabel(StrEnum):
    OVERPRICED = "overpriced"
    ON_PRICE = "on_price"
    UNDERPRICED = "underpriced"


@dataclass(frozen=True, slots=True)
class LabelThresholds:
    """Scores strictly above `upper` are overpriced, strictly below `lower` underpriced, else on
    price (so exactly +/-33 is on price)."""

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


def _check_multiplier(name: str, value: Decimal) -> None:
    if not value.is_finite() or not Decimal(0) <= value <= MULTIPLIER_MAX:
        raise InvalidValueError(f"scaling {name} must be within 0..3")
    exponent = value.normalize().as_tuple().exponent
    if isinstance(exponent, int) and exponent < -MULTIPLIER_DP:
        raise InvalidValueError(f"scaling {name} takes at most 2 decimals")


@dataclass(frozen=True, slots=True)
class ValuationScaling:
    """The multiplier on a month's base amount for each Portfolio label (0..3, at most 2 dp)."""

    overpriced: Decimal = Decimal("1.5")
    on_price: Decimal = Decimal("0.75")
    underpriced: Decimal = Decimal(0)

    def __post_init__(self) -> None:
        for name in ("overpriced", "on_price", "underpriced"):
            value: object = getattr(self, name)
            if not isinstance(value, Decimal):
                raise TypeError(f"scaling {name} must be a Decimal")
            _check_multiplier(name, value)

    def multiplier(self, label: ValuationLabel) -> Decimal:
        match label:
            case ValuationLabel.OVERPRICED:
                return self.overpriced
            case ValuationLabel.ON_PRICE:
                return self.on_price
            case ValuationLabel.UNDERPRICED:
                return self.underpriced


class ScalingEffectKind(StrEnum):
    MORE = "more"
    LESS = "less"
    BASE = "base"
    NEVER = "never"


@dataclass(frozen=True, slots=True)
class ScalingEffect:
    """What a multiplier does to a month's Base amount: sell `percent` more or less than it,
    exactly it (`base`, 0) or nothing (`never`, 100)."""

    kind: ScalingEffectKind
    percent: int

    @classmethod
    def of(cls, multiplier: Decimal) -> ScalingEffect:
        _check_multiplier("multiplier", multiplier)
        percent = int(abs(multiplier - 1) * 100)
        if multiplier == 0:
            return cls(ScalingEffectKind.NEVER, percent)
        if multiplier > 1:
            return cls(ScalingEffectKind.MORE, percent)
        if multiplier < 1:
            return cls(ScalingEffectKind.LESS, percent)
        return cls(ScalingEffectKind.BASE, percent)


def weighted_score(weighted: Iterable[tuple[Decimal, int]]) -> int | None:
    """The holdings-value-weighted score: sum(value x score) / sum(value), rounded half-even to a
    whole score so it classifies like a Symbol's score. None when no value carries a score."""
    total = Decimal(0)
    weighted_sum = Decimal(0)
    for value, score in weighted:
        total += value
        weighted_sum += value * score
    if total <= 0:
        return None
    return int((weighted_sum / total).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
