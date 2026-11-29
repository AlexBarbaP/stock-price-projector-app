"""Consensus over model results (spec 08 Grill Decision 13)."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.valuation import TargetPrices, ValuationScore

WEIGHT_PLACES = Decimal("0.01")
"""A weight is a percentage with 2 decimal places."""
TOTAL_WEIGHT = Decimal(100)
"""The weights of a saved settings document total exactly this many percent."""
MAX_WEIGHT = TOTAL_WEIGHT
"""Cap on a weight: a model cannot weigh more than the whole."""


def default_weights[K](keys: Sequence[K]) -> dict[K, Decimal]:
    """An equal split of `TOTAL_WEIGHT` in 2 dp; the rounding remainder goes to the first key, so
    the shares always total exactly `TOTAL_WEIGHT` whatever the number of keys."""
    share = (TOTAL_WEIGHT / len(keys)).quantize(WEIGHT_PLACES, rounding=ROUND_HALF_EVEN)
    shares = {key: share for key in keys}
    shares[keys[0]] += TOTAL_WEIGHT - share * len(keys)
    return shares


def _as_decimal(weight: Decimal | int) -> Decimal:
    if isinstance(weight, float):
        raise InvalidValueError("a weight must be a Decimal, converted at the boundary")
    value = Decimal(weight)
    if not value.is_finite():
        raise InvalidValueError("a weight must be finite")
    return value


class ModelWeights:
    """Weight in percent per model, each within 0..`MAX_WEIGHT` with at most 2 decimals; a model
    not named weighs its default share. The settings require the four to total `TOTAL_WEIGHT`;
    the shares below are relative, so they hold for any total."""

    __slots__ = ("_weights",)

    def __init__(self, weights: Mapping[ModelId, Decimal | int] | None = None) -> None:
        given = {model: _as_decimal(weight) for model, weight in (weights or {}).items()}
        for model, weight in given.items():
            if not 0 <= weight <= MAX_WEIGHT:
                raise InvalidValueError(
                    f"weight of {model.display_name} must be between 0 and {MAX_WEIGHT}"
                )
            if weight != weight.quantize(WEIGHT_PLACES):
                raise InvalidValueError(
                    f"weight of {model.display_name} must have at most 2 decimal places"
                )
        defaults = default_weights(list(ModelId))
        self._weights = {
            model: given.get(model, defaults[model]).quantize(WEIGHT_PLACES) for model in ModelId
        }

    def of(self, model: ModelId) -> Decimal:
        return self._weights[model]

    @property
    def total(self) -> Decimal:
        return sum(self._weights.values(), Decimal(0))

    def target_share(self, model: ModelId) -> float:
        """The model's fraction of the consensus targets (0 when no weight is left)."""
        total = self.total
        return float(self._weights[model] / total) if total > 0 else 0.0

    def score_share(self, model: ModelId) -> float:
        """The model's fraction of the consensus score; Monte Carlo never counts in it."""
        if model is ModelId.MONTE_CARLO:
            return 0.0
        total = sum(
            (w for m, w in self._weights.items() if m is not ModelId.MONTE_CARLO), Decimal(0)
        )
        return float(self._weights[model] / total) if total > 0 else 0.0

    def __eq__(self, other: object) -> bool:
        return isinstance(other, ModelWeights) and self._weights == other._weights

    def __hash__(self) -> int:
        return hash(tuple(self._weights.items()))

    def __repr__(self) -> str:
        inner = ", ".join(f"{model.value}={weight}" for model, weight in self._weights.items())
        return f"ModelWeights({inner})"


@dataclass(frozen=True, slots=True)
class ConsensusResult:
    """Weighted targets and score; either is None when no weight remains for it."""

    targets: TargetPrices | None
    score: float | None
    models_used: tuple[ModelId, ...]


def consensus(results: Sequence[ModelResult], weights: ModelWeights) -> ConsensusResult:
    """Weighted mean of targets over models with targets and of scores over models with
    a score; Monte Carlo never counts in the score. Remaining weights are re-normalised."""
    weighted = [r for r in results if weights.of(r.model) > 0]
    with_targets = [
        (float(weights.of(r.model)), r.targets) for r in weighted if r.targets is not None
    ]
    with_score = [
        (float(weights.of(r.model)), r.score)
        for r in weighted
        if r.score is not None and r.model is not ModelId.MONTE_CARLO
    ]
    return ConsensusResult(
        targets=_weighted_targets(with_targets),
        score=_weighted_score(with_score),
        models_used=tuple(
            r.model
            for r in weighted
            if r.targets is not None or (r.score is not None and r.model is not ModelId.MONTE_CARLO)
        ),
    )


def _weighted_mean(pairs: Sequence[tuple[float, float]]) -> float:
    """Weighted mean, kept within the values' range against float rounding."""
    total = math.fsum(w for w, _ in pairs)
    mean = math.fsum(w * v for w, v in pairs) / total
    values = [v for _, v in pairs]
    return min(max(mean, min(values)), max(values))


def _weighted_targets(pairs: Sequence[tuple[float, TargetPrices]]) -> TargetPrices | None:
    if not pairs:
        return None
    return TargetPrices(
        low=_weighted_mean([(w, t.low) for w, t in pairs]),
        fair=_weighted_mean([(w, t.fair) for w, t in pairs]),
        high=_weighted_mean([(w, t.high) for w, t in pairs]),
    )


def _weighted_score(pairs: Sequence[tuple[float, float]]) -> float | None:
    if not pairs:
        return None
    return ValuationScore.clamp(_weighted_mean(pairs)).value
