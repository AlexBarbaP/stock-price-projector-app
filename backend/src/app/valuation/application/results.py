"""Result types of the valuation use cases: Decimal at the boundary, no numpy, no floats."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_EVEN, Decimal
from enum import StrEnum

from app.shared_kernel.currency import Currency
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import from_model_float
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.accuracy import DEFAULT_MIN_SAMPLES
from app.valuation.domain.analysis_period import PeriodPreset, PeriodSuggestionRule
from app.valuation.domain.consensus import ModelWeights
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.sell_window import DAYS_PER_MONTH, DAYS_PER_YEAR, SellWindow
from app.valuation.domain.target_source import TargetSource
from app.valuation.domain.valuation import LabelThresholds, ValuationLabel
from app.valuation.domain.valuation_settings import ModelParameters, ValuationSettings

_RATIO_QUANTUM = Decimal("0.0001")


def ratio_4dp(value: float) -> Decimal:
    """A probability or ratio to 4 dp, half-even (ADR 0044); not a price, though the places
    match. The one conversion from model floats to the boundary."""
    return from_model_float(float(value)).quantize(_RATIO_QUANTUM, rounding=ROUND_HALF_EVEN)


@dataclass(frozen=True, slots=True)
class TargetsView:
    """Low / fair / high price at the window end, 4 dp."""

    low: Decimal
    fair: Decimal
    high: Decimal


@dataclass(frozen=True, slots=True)
class WarningView:
    kind: str
    have: int
    need: int
    text: str


class AccuracyStatus(StrEnum):
    MEASURED = "measured"
    NOT_ENOUGH_HISTORY = "not_enough_history"
    NOT_APPLICABLE = "not_applicable"


@dataclass(frozen=True, slots=True)
class AccuracyView:
    """An accuracy result at the boundary: ratios as Decimal at 4 dp (spec 09, Grill Decision 11).

    Measured: hit rate, median error, median absolute error and samples. Not enough history:
    samples only. Not applicable: the reason only."""

    status: AccuracyStatus
    hit_rate: Decimal | None = None
    median_error: Decimal | None = None
    median_abs_error: Decimal | None = None
    samples: int | None = None
    reason: str | None = None
    min_samples: int = DEFAULT_MIN_SAMPLES
    """The Evaluation dates needed before the result is measured."""


@dataclass(frozen=True, slots=True)
class ModelProjection:
    model: ModelId
    targets: TargetsView | None
    score: int | None
    no_value_reason: str | None
    warnings: tuple[WarningView, ...]
    touch_probability: Decimal | None
    """Monte Carlo only: the chance of touching the high target, 4 dp."""
    accuracy: AccuracyView | None = None
    """None when the projection was made without the accuracy check."""
    label: ValuationLabel | None = None
    """The label of `score` under the stored thresholds; None without a score."""


@dataclass(frozen=True, slots=True)
class ConsensusProjection:
    targets: TargetsView | None
    score: int | None
    models_used: tuple[ModelId, ...]


@dataclass(frozen=True, slots=True)
class NoticeView:
    kind: str
    model: ModelId
    text: str


@dataclass(frozen=True, slots=True)
class TargetSourceProjection:
    default_model: ModelId | None
    """None when the target source is the consensus."""
    targets: TargetsView | None
    score: int | None
    label: ValuationLabel | None
    notices: tuple[NoticeView, ...]
    accuracy: AccuracyView | None = None
    """The consensus's accuracy, or the default model's (the consensus's when its targets fell
    back); None when the projection was made without the accuracy check."""
    high_vs_last_close: Decimal | None = None
    """`high / last close - 1`, 4 dp; None without targets."""
    summary: str = ""


@dataclass(frozen=True, slots=True)
class Band:
    """Low / fair / high lines from the last price date (at the last close) to the window end.

    `model` is None for the target source's band."""

    model: ModelId | None
    start_date: date
    end_date: date
    start_price: Decimal
    low: Decimal
    fair: Decimal
    high: Decimal


@dataclass(frozen=True, slots=True)
class Projection:
    symbol_id: SymbolId
    currency: Currency
    """The currency the Symbol's prices, history and targets are quoted in."""
    last_price_date: date
    data_age: timedelta
    period: DateRange
    period_preset: PeriodPreset | None
    window: SellWindow
    window_end: date
    suggested_period: PeriodPreset
    models: tuple[ModelProjection, ...]
    consensus: ConsensusProjection
    target_source: TargetSourceProjection
    thresholds: LabelThresholds
    """The stored Label thresholds the label was classified with."""
    history: tuple[tuple[date, Decimal], ...]
    bands: tuple[Band, ...]


@dataclass(frozen=True, slots=True)
class WindowValuation:
    """One Symbol's valuation for a sell window, from the period the settings suggest for it.

    The targets are Money at 4 dp in the Symbol's currency; all are None, with the score and
    label, when the models give no value."""

    symbol_id: SymbolId
    period: PeriodPreset
    last_price_date: date
    window_end: date
    score: int | None
    label: ValuationLabel | None
    high_target: Money | None
    low_target: Money | None
    fair_target: Money | None
    notices: tuple[NoticeView, ...]


@dataclass(frozen=True, slots=True)
class WindowValuations:
    """`items` has no entry for a Symbol without stored prices. `thresholds` are the stored
    ones, for callers that map their own score to a label."""

    items: Mapping[SymbolId, WindowValuation]
    thresholds: LabelThresholds


@dataclass(frozen=True, slots=True)
class SymbolLabelView:
    """A label board entry: the Symbol's label and score for the 1-month window's period."""

    symbol_id: SymbolId
    label: ValuationLabel
    score: int
    period: PeriodPreset
    last_price_date: date


@dataclass(frozen=True, slots=True)
class WeightShareView:
    """A model's fractions (0 to 1, 4 dp) of the consensus targets and of the consensus score."""

    targets: Decimal
    score: Decimal


_WHOLE_TOLERANCE = 1e-9


def _close(value: float) -> bool:
    return value >= 1 and abs(value - round(value)) < _WHOLE_TOLERANCE


def _plural(count: int, unit: str) -> str:
    return f"{count} {unit}" if count == 1 else f"{count} {unit}s"


def _window_words(max_days: float) -> str:
    """A step's upper bound in whole years, else whole months, else days."""
    if _close(years := max_days / DAYS_PER_YEAR):
        return _plural(round(years), "year")
    if _close(months := max_days / DAYS_PER_MONTH):
        return _plural(round(months), "month")
    return f"{max_days:g} days"


@dataclass(frozen=True, slots=True)
class PeriodRuleLabelsView:
    """The Period step labels: one per step of the period rule, in order, and the longer step
    ("Up to 1 month", "Longer than 2 years")."""

    steps: tuple[str, ...]
    longer: str

    @classmethod
    def of(cls, rule: PeriodSuggestionRule) -> PeriodRuleLabelsView:
        words = [_window_words(max_days) for max_days, _ in rule.steps]
        return cls(
            steps=tuple(f"Up to {w}" for w in words),
            longer=f"Longer than {words[-1]}" if words else "Any window",
        )


@dataclass(frozen=True, slots=True)
class ValuationSettingsView:
    """The stored valuation settings as a query returns them (the defaults at version 0)."""

    target_source: TargetSource
    weights: ModelWeights
    thresholds: LabelThresholds
    parameters: ModelParameters
    period_rule: PeriodSuggestionRule
    min_points: Mapping[ModelId, int]
    settings_version: int
    weight_shares: Mapping[ModelId, WeightShareView]
    weight_share_total: WeightShareView
    """The Target shares and the Score shares summed before rounding."""
    period_rule_labels: PeriodRuleLabelsView

    @classmethod
    def of(cls, settings: ValuationSettings) -> ValuationSettingsView:
        weights = settings.weights
        return cls(
            target_source=settings.target_source,
            weights=settings.weights,
            thresholds=settings.thresholds,
            parameters=settings.parameters,
            period_rule=settings.period_rule,
            min_points=settings.min_points,
            settings_version=settings.settings_version,
            weight_shares={
                m: WeightShareView(
                    ratio_4dp(settings.weights.target_share(m)),
                    ratio_4dp(settings.weights.score_share(m)),
                )
                for m in ModelId
            },
            weight_share_total=WeightShareView(
                ratio_4dp(math.fsum(weights.target_share(m) for m in ModelId)),
                ratio_4dp(math.fsum(weights.score_share(m) for m in ModelId)),
            ),
            period_rule_labels=PeriodRuleLabelsView.of(settings.period_rule),
        )
