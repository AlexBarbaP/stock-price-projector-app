"""Target source and its resolution (spec 08 Grill Decisions 13 and 14).

The target source is the consensus or one default model. A default model without
targets or without a score takes that part from the consensus, each with a notice.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from app.valuation.domain.consensus import ConsensusResult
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
    notices: tuple[TargetSourceNotice, ...] = ()


def resolve_target_source(
    results: Sequence[ModelResult],
    consensus: ConsensusResult,
    source: TargetSource,
    thresholds: LabelThresholds,
) -> TargetSourceResult:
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
        notices=tuple(notices),
    )
