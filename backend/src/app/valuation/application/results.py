"""Result types of the valuation use cases: Decimal at the boundary, no numpy, no floats."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from app.shared_kernel.date_range import DateRange
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.domain.analysis_period import PeriodPreset
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.valuation import ValuationLabel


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


@dataclass(frozen=True, slots=True)
class ModelProjection:
    model: ModelId
    targets: TargetsView | None
    score: int | None
    no_value_reason: str | None
    warnings: tuple[WarningView, ...]
    touch_probability: Decimal | None
    """Monte Carlo only: the chance of touching the high target, 4 dp."""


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
    history: tuple[tuple[date, Decimal], ...]
    bands: tuple[Band, ...]
