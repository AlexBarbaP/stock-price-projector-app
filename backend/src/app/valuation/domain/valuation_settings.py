"""Valuation settings as the use cases read them (defaults until the settings ticket)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from app.valuation.domain.analysis_period import PeriodSuggestionRule
from app.valuation.domain.consensus import ModelWeights
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.models import DEFAULT_MIN_POINTS
from app.valuation.domain.target_source import Consensus, TargetSource
from app.valuation.domain.valuation import LabelThresholds


@dataclass(frozen=True, slots=True)
class ValuationSettings:
    target_source: TargetSource = field(default_factory=Consensus)
    weights: ModelWeights = field(default_factory=ModelWeights)
    thresholds: LabelThresholds = field(default_factory=LabelThresholds)
    period_rule: PeriodSuggestionRule = field(default_factory=PeriodSuggestionRule)
    min_points: Mapping[ModelId, int] = field(default_factory=lambda: dict(DEFAULT_MIN_POINTS))
