"""Target source and its resolution (spec 08 Grill Decisions 13 and 14).

The target source is the consensus or one default model. A default model without
targets or without a score takes that part from the consensus, each with a notice.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.valuation.domain.consensus import ConsensusResult, ModelWeights
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.valuation import LabelThresholds, TargetPrices, ValuationLabel


@dataclass(frozen=True, slots=True)
class Consensus:
    """Target source: the consensus of all models."""


@dataclass(frozen=True, slots=True)
class DefaultModel:
    """Target source: one model chosen in settings."""

    model_id: ModelId


type TargetSource = Consensus | DefaultModel


class NoticeKind(StrEnum):
    TARGETS_FROM_CONSENSUS = "targets_from_consensus"
    SCORE_FROM_CONSENSUS = "score_from_consensus"


@dataclass(frozen=True, slots=True)
class TargetSourceNotice:
    """The default model lacked targets or a score; the consensus filled in."""

    kind: NoticeKind
    model: ModelId

    @property
    def text(self) -> str:
        part = "targets" if self.kind is NoticeKind.TARGETS_FROM_CONSENSUS else "score"
        return f"{self.model.display_name} gives no {part}; the {part} come from the consensus."


@dataclass(frozen=True, slots=True)
class TargetSourceResult:
    """Targets, integer score (rounded half-even) and the label taken from that score."""

    source: TargetSource
    targets: TargetPrices | None
    score: int | None
    label: ValuationLabel | None
    summary: str
    """Where the targets and score come from, in a sentence."""
    notices: tuple[TargetSourceNotice, ...] = ()


def resolve_target_source(
    results: Sequence[ModelResult],
    consensus: ConsensusResult,
    source: TargetSource,
    thresholds: LabelThresholds,
    weights: ModelWeights,
    period: str,
) -> TargetSourceResult:
    """The targets, score and label from the chosen source, with the sentence that explains it;
    `period` is the analysis period as shown in that sentence."""
    targets, raw_score = consensus.targets, consensus.score
    notices: list[TargetSourceNotice] = []
    if isinstance(source, DefaultModel):
        model = source.model_id
        own = next((r for r in results if r.model is model), None)
        if own is not None and own.targets is not None:
            targets = own.targets
        else:
            notices.append(TargetSourceNotice(NoticeKind.TARGETS_FROM_CONSENSUS, model))
        # Monte Carlo never gives a score (Grill Decision 13): it always takes the consensus one.
        if own is not None and own.score is not None and model is not ModelId.MONTE_CARLO:
            raw_score = own.score
        else:
            notices.append(TargetSourceNotice(NoticeKind.SCORE_FROM_CONSENSUS, model))
    score = None if raw_score is None else round(raw_score)  # round() is half-even
    return TargetSourceResult(
        source=source,
        targets=targets,
        score=score,
        label=None if score is None else thresholds.classify(score),
        summary=_explain(results, source, notices, weights, period),
        notices=tuple(notices),
    )


def _names(models: Sequence[ModelId]) -> str:
    names = [m.display_name for m in models]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


_COUNT_WORDS = ("no", "one", "two", "three", "four")
_PERCENT_STEP = Decimal("0.01")


def _equal_within_rounding(weights: ModelWeights) -> bool:
    """The non-zero weights differ by at most one percent step (33.34/33.33/33.33 is equal)."""
    counted = [w for m in ModelId if (w := weights.of(m)) > 0]
    return max(counted) - min(counted) <= _PERCENT_STEP


def _consensus_summary(results: Sequence[ModelResult], weights: ModelWeights, period: str) -> str:
    weighted = [r for r in results if weights.of(r.model) > 0]
    if not weighted:
        return "every weight is 0, so no model counts in the consensus"
    no_targets = [r.model for r in weighted if r.targets is None]
    if no_targets:
        verb = "gives" if len(no_targets) == 1 else "give"
        return f"{_names(no_targets)} {verb} no targets for this window, the others are re-weighted"
    few = [r for r in weighted if r.warnings]
    if few:
        count = _COUNT_WORDS[len(few)]
        noun = "model has" if len(few) == 1 else "models have"
        return f"{count} {noun} too few data points in {period}"
    parts = ["equal weights" if _equal_within_rounding(weights) else "your weights"]
    if any(r.model is ModelId.MONTE_CARLO for r in weighted):
        parts.append("Monte Carlo not in the score")
    left_out = [m for m in ModelId if weights.of(m) == 0]
    if left_out:
        parts.append(f"{_names(left_out)} left out by weight 0")
    return ", ".join(parts)


def _explain(
    results: Sequence[ModelResult],
    source: TargetSource,
    notices: Sequence[TargetSourceNotice],
    weights: ModelWeights,
    period: str,
) -> str:
    """One sentence on the source of the targets and score, in the design's wording: why a
    default model fell back to the consensus, which models give no targets, how many have too
    few data points in `period`, or else the weighting."""
    if isinstance(source, DefaultModel):
        name = source.model_id.display_name
        kinds = {n.kind for n in notices}
        if NoticeKind.TARGETS_FROM_CONSENSUS in kinds:
            return f"your default model, {name}, gives no value for this window"
        if kinds:
            return f"your default model, {name}, gives no score; the score comes from the consensus"
        return f"your default model, {name}"
    return _consensus_summary(results, weights, period)
