"""Consensus over model results (spec 08 Grill Decision 13)."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.valuation import TargetPrices, ValuationScore

DEFAULT_WEIGHT = 1.0
MAX_WEIGHT = 1000.0
"""Cap on a weight: a huge finite weight would overflow the weighted sums into NaN."""


class ModelWeights:
    """Weight per model, each within 0..`MAX_WEIGHT`; a model not named weighs 1.0."""

    __slots__ = ("_weights",)

    def __init__(self, weights: Mapping[ModelId, float] | None = None) -> None:
        given = dict(weights or {})
        for model, weight in given.items():
            if not math.isfinite(weight) or not 0 <= weight <= MAX_WEIGHT:
                raise InvalidValueError(
                    f"weight of {model.display_name} must be between 0 and {MAX_WEIGHT:g}"
                )
        self._weights = {model: given.get(model, DEFAULT_WEIGHT) for model in ModelId}

    def of(self, model: ModelId) -> float:
        return self._weights[model]

    def target_share(self, model: ModelId) -> float:
        """The model's fraction of the consensus targets (0 when no weight is left)."""
        total = math.fsum(self._weights.values())
        return self._weights[model] / total if total > 0 else 0.0

    def score_share(self, model: ModelId) -> float:
        """The model's fraction of the consensus score; Monte Carlo never counts in it."""
        if model is ModelId.MONTE_CARLO:
            return 0.0
        total = math.fsum(w for m, w in self._weights.items() if m is not ModelId.MONTE_CARLO)
        return self._weights[model] / total if total > 0 else 0.0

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
    with_targets = [(weights.of(r.model), r.targets) for r in weighted if r.targets is not None]
    with_score = [
        (weights.of(r.model), r.score)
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
