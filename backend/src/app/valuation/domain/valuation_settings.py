"""The ValuationSettings aggregate: one per installation (spec 08)."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import TypedDict, Unpack

from app.shared_kernel.errors import InvalidValueError
from app.valuation.domain.analysis_period import PeriodSuggestionRule
from app.valuation.domain.consensus import TOTAL_WEIGHT, ModelWeights
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.models import DEFAULT_MIN_POINTS, HARD_FLOORS
from app.valuation.domain.models.monte_carlo import MAX_PATHS, MIN_PATHS, MonteCarloParams
from app.valuation.domain.models.record_high import RecordHighParams
from app.valuation.domain.models.technical import MIN_INDICATOR_LENGTH, TechnicalParams
from app.valuation.domain.models.trend_channel import TrendChannelParams
from app.valuation.domain.target_source import Consensus, TargetSource
from app.valuation.domain.valuation import LabelThresholds


class InvalidSettingsError(InvalidValueError):
    """A settings rule broke; `field` is the path of the offending part in the settings document
    (empty: the document as a whole)."""

    def __init__(self, message: str, field: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.field = field


class Sections(TypedDict, total=False):
    """The replaceable parts of the settings: the one list of sections."""

    target_source: TargetSource
    weights: ModelWeights
    thresholds: LabelThresholds
    parameters: ModelParameters
    period_rule: PeriodSuggestionRule
    min_points: Mapping[ModelId, int]


SECTIONS = tuple(Sections.__annotations__)


@dataclass(frozen=True, slots=True)
class ModelParameters:
    """The parameter sets of the four models."""

    trend_channel: TrendChannelParams = field(default_factory=TrendChannelParams)
    monte_carlo: MonteCarloParams = field(default_factory=MonteCarloParams)
    record_high: RecordHighParams = field(default_factory=RecordHighParams)
    technical: TechnicalParams = field(default_factory=TechnicalParams)

    def __post_init__(self) -> None:
        if not math.isfinite(self.trend_channel.k) or self.trend_channel.k <= 0:
            raise InvalidSettingsError(
                "trend channel k must be finite and > 0", ("parameters", "trend_channel_k")
            )
        if not MIN_PATHS <= self.monte_carlo.paths <= MAX_PATHS:
            raise InvalidSettingsError(
                f"Monte Carlo paths must be {MIN_PATHS}..{MAX_PATHS}",
                ("parameters", "monte_carlo_paths"),
            )
        for name in ("bollinger_length", "rsi_length", "moving_average_length"):
            if getattr(self.technical, name) < MIN_INDICATOR_LENGTH:
                raise InvalidSettingsError(
                    f"technical {name} must be >= {MIN_INDICATOR_LENGTH}",
                    ("parameters", "technical", name),
                )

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
    min_points: Mapping[ModelId, int] = DEFAULT_MIN_POINTS
    settings_version: int = 0

    def __post_init__(self) -> None:
        # A copy behind a read-only view: neither the caller's dict nor a later write reaches it.
        object.__setattr__(self, "min_points", MappingProxyType(dict(self.min_points)))
        if self.settings_version < 0:
            raise InvalidValueError("settings version must be >= 0")
        if self.weights.total != TOTAL_WEIGHT:
            raise InvalidSettingsError(
                f"Weights must total {TOTAL_WEIGHT}%; they total {self.weights.total:.2f}%",
                ("weights",),
            )
        if not any(self.weights.of(m) > 0 for m in ModelId if m is not ModelId.MONTE_CARLO):
            raise InvalidSettingsError(
                "at least one model other than Monte Carlo needs a weight > 0", ("weights",)
            )
        if set(self.min_points) != set(ModelId):
            raise InvalidSettingsError("minimum data points must name every model", ("min_points",))
        for model, points in self.min_points.items():
            floor = self.parameters.hard_floor(model)
            if points < floor:
                raise InvalidSettingsError(
                    f"minimum data points of {model.display_name} must be >= {floor}",
                    ("min_points", model.value),
                )

    def update(self, **sections: Unpack[Sections]) -> SettingsUpdate:
        """Replace the given sections (the others stay). The version goes up only when something
        changed. Raises `InvalidValueError` when the result breaks an invariant."""
        proposed = replace(self, **sections)
        changed = tuple(s for s in SECTIONS if getattr(proposed, s) != getattr(self, s))
        if not changed:
            return SettingsUpdate(self, ())
        bumped = replace(proposed, settings_version=self.settings_version + 1)
        return SettingsUpdate(bumped, changed)
