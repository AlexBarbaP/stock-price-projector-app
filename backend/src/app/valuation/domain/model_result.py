"""Model id, model warning and model result: what one model gives for a symbol."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.accuracy import AccuracyResult
from app.valuation.domain.valuation import SCORE_LIMIT, TargetPrices


class ModelId(StrEnum):
    TREND_CHANNEL = "trend_channel"
    MONTE_CARLO = "monte_carlo"
    RECORD_HIGH = "record_high"
    TECHNICAL = "technical"

    @property
    def display_name(self) -> str:
        return _DISPLAY_NAMES[self]


_DISPLAY_NAMES = {
    ModelId.TREND_CHANNEL: "Log-linear trend channel",
    ModelId.MONTE_CARLO: "Monte Carlo (GBM)",
    ModelId.RECORD_HIGH: "Record high / drawdown",
    ModelId.TECHNICAL: "Technical indicators",
}


class WarningKind(StrEnum):
    TOO_FEW_DATA = "too_few_data"


@dataclass(frozen=True, slots=True)
class ModelWarning:
    kind: WarningKind
    model: ModelId
    have: int
    need: int

    @classmethod
    def too_few_data(cls, model: ModelId, *, have: int, need: int) -> ModelWarning:
        return cls(WarningKind.TOO_FEW_DATA, model, have, need)

    @property
    def text(self) -> str:
        return (
            f"{self.model.display_name}: the period holds {self.have} closes; "
            f"{self.need} are needed for a stable result."
        )


@dataclass(frozen=True, slots=True)
class ModelResult:
    """Targets optional, score optional; a model without targets says why.

    `accuracy` is the model's accuracy result for the same period and window, None when the
    projection was made without the accuracy check."""

    model: ModelId
    targets: TargetPrices | None
    score: float | None = None
    no_value_reason: str | None = None
    warnings: tuple[ModelWarning, ...] = ()
    touch_probability: float | None = None
    accuracy: AccuracyResult | None = None

    def __post_init__(self) -> None:
        if self.targets is None and not self.no_value_reason:
            raise InvalidValueError("a model result has neither targets nor a no-value reason")
        if self.targets is not None and self.no_value_reason:
            raise InvalidValueError("a model result has both targets and a no-value reason")
        if self.score is not None and not -SCORE_LIMIT <= self.score <= SCORE_LIMIT:
            raise InvalidValueError(f"model score must be within -100..100, got {self.score}")
        self._check_touch_probability()

    def _check_touch_probability(self) -> None:
        if self.touch_probability is None:
            return
        if self.model is not ModelId.MONTE_CARLO:
            raise InvalidValueError("only the Monte Carlo model gives a touch probability")
        if not 0.0 <= self.touch_probability <= 1.0 or math.isnan(self.touch_probability):
            raise InvalidValueError("touch probability must be within 0..1")

    @classmethod
    def no_value(
        cls,
        model: ModelId,
        reason: str,
        *,
        score: float | None = None,
        warnings: tuple[ModelWarning, ...] = (),
    ) -> ModelResult:
        return cls(
            model=model, targets=None, score=score, no_value_reason=reason, warnings=warnings
        )
