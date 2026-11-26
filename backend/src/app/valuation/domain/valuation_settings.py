"""The ValuationSettings aggregate: one per installation (spec 08)."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from types import MappingProxyType

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.analysis_period import PeriodSuggestionRule
from app.valuation.domain.consensus import ModelWeights
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.models import DEFAULT_MIN_POINTS, monte_carlo, record_high, trend_channel
from app.valuation.domain.models.monte_carlo import MonteCarloParams
from app.valuation.domain.models.record_high import RecordHighParams
from app.valuation.domain.models.technical import TechnicalParams
from app.valuation.domain.models.trend_channel import TrendChannelParams
from app.valuation.domain.target_source import Consensus, TargetSource
from app.valuation.domain.valuation import LabelThresholds

MIN_PATHS = 1_000
MAX_PATHS = monte_carlo.MAX_PATHS
MIN_INDICATOR_LENGTH = 2
HARD_FLOORS: Mapping[ModelId, int] = MappingProxyType(
    {
        ModelId.TREND_CHANNEL: trend_channel.HARD_FLOOR,
        ModelId.MONTE_CARLO: monte_carlo.HARD_FLOOR,
        ModelId.RECORD_HIGH: record_high.HARD_FLOOR,
    }
)
"""Closes below which a model gives no value; the technical floor follows its lengths."""

SECTIONS = ("target_source", "weights", "thresholds", "parameters", "period_rule", "min_points")


@dataclass(frozen=True, slots=True)
class ModelParameters:
    """The parameter sets of the four models."""

    trend_channel: TrendChannelParams = field(default_factory=TrendChannelParams)
    monte_carlo: MonteCarloParams = field(default_factory=MonteCarloParams)
    record_high: RecordHighParams = field(default_factory=RecordHighParams)
    technical: TechnicalParams = field(default_factory=TechnicalParams)

    def __post_init__(self) -> None:
        if not math.isfinite(self.trend_channel.k) or self.trend_channel.k <= 0:
            raise InvalidValueError("trend channel k must be finite and > 0")
        if not MIN_PATHS <= self.monte_carlo.paths <= MAX_PATHS:
            raise InvalidValueError(f"Monte Carlo paths must be {MIN_PATHS}..{MAX_PATHS}")
        for name in ("bollinger_length", "rsi_length", "moving_average_length"):
            if getattr(self.technical, name) < MIN_INDICATOR_LENGTH:
                raise InvalidValueError(f"technical {name} must be >= {MIN_INDICATOR_LENGTH}")

    def hard_floor(self, model: ModelId) -> int:
        if model is ModelId.TECHNICAL:
            return self.technical.score_floor
        return HARD_FLOORS[model]


@dataclass(frozen=True, slots=True)
class SettingsUpdate:
    """The settings after an update and the sections that changed (empty: nothing changed)."""

    settings: ValuationSettings
    changed: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ValuationSettings:
    target_source: TargetSource = field(default_factory=Consensus)
    weights: ModelWeights = field(default_factory=ModelWeights)
    thresholds: LabelThresholds = field(default_factory=LabelThresholds)
    parameters: ModelParameters = field(default_factory=ModelParameters)
    period_rule: PeriodSuggestionRule = field(default_factory=PeriodSuggestionRule)
    min_points: Mapping[ModelId, int] = field(default_factory=lambda: dict(DEFAULT_MIN_POINTS))
    settings_version: int = 0

    def __post_init__(self) -> None:
        if self.settings_version < 0:
            raise InvalidValueError("settings version must be >= 0")
        if not any(self.weights.of(m) > 0 for m in ModelId if m is not ModelId.MONTE_CARLO):
            raise InvalidValueError("at least one model other than Monte Carlo needs a weight > 0")
        if set(self.min_points) != set(ModelId):
            raise InvalidValueError("minimum data points must name every model")
        for model, points in self.min_points.items():
            floor = self.parameters.hard_floor(model)
            if points < floor:
                raise InvalidValueError(
                    f"minimum data points of {model.display_name} must be >= {floor}"
                )

    def update(
        self,
        *,
        target_source: TargetSource | None = None,
        weights: ModelWeights | None = None,
        thresholds: LabelThresholds | None = None,
        parameters: ModelParameters | None = None,
        period_rule: PeriodSuggestionRule | None = None,
        min_points: Mapping[ModelId, int] | None = None,
    ) -> SettingsUpdate:
        """Replace the given sections (None keeps the current one). The version goes up only
        when something changed. Raises `InvalidValueError` when the result breaks an invariant."""
        proposed = ValuationSettings(
            target_source=self.target_source if target_source is None else target_source,
            weights=self.weights if weights is None else weights,
            thresholds=self.thresholds if thresholds is None else thresholds,
            parameters=self.parameters if parameters is None else parameters,
            period_rule=self.period_rule if period_rule is None else period_rule,
            min_points=self.min_points if min_points is None else dict(min_points),
            settings_version=self.settings_version,
        )
        changed = tuple(s for s in SECTIONS if getattr(proposed, s) != getattr(self, s))
        if not changed:
            return SettingsUpdate(self, ())
        bumped = replace(proposed, settings_version=self.settings_version + 1)
        return SettingsUpdate(bumped, changed)
