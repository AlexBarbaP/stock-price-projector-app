"""Published application interface of the valuation module.

Other modules may import only this file. `ValuationApi` serves window valuations, the label
board and GBM simulation; the events, the value objects and every type that appears in the
published result types (including `PeriodPreset`, `ModelId` and `NoticeView`) are re-exported
here for specs 10, 11 and 12.
"""

from collections.abc import Sequence
from datetime import date
from typing import ClassVar, Protocol
from uuid import UUID

from app.ports.events import DomainEvent
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.results import (
    Band,
    ConsensusProjection,
    ModelProjection,
    NoticeView,
    Projection,
    SymbolLabelView,
    TargetSourceProjection,
    TargetsView,
    WarningView,
    WindowValuation,
    WindowValuations,
)
from app.valuation.application.simulate_gbm import GbmSimulationRequest, GbmSimulationResult
from app.valuation.domain.analysis_period import PeriodPreset
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.sell_window import SellWindow, WindowUnit
from app.valuation.domain.valuation import LabelThresholds, ValuationLabel

SELL_WINDOW_PRESETS: tuple[SellWindow, ...] = SellWindow.PRESETS
"""The sell window presets 1M, 3M, 6M, 1Y, 2Y, 5Y (spec 12 precomputes exactly these)."""


class ValuationSettingsChanged(DomainEvent):
    """The owner changed the valuation settings. `changed` names the sections (`target_source`,
    `weights`, `thresholds`, `parameters`, `period_rule`, `min_points`); no values."""

    event_type: ClassVar[str] = "valuation.ValuationSettingsChanged"
    settings_version: int
    changed: tuple[str, ...]


class ValuationLabelChanged(DomainEvent):
    """A Symbol's label for the 1-month window changed. Defined here, **published only by spec
    12** from its daily recalculation; the label board refresh and live projections never do."""

    event_type: ClassVar[str] = "valuation.ValuationLabelChanged"
    symbol_id: UUID
    old_label: ValuationLabel | None
    new_label: ValuationLabel
    score: int
    last_price_date: date


class ValuationApi(Protocol):
    """The valuation module's published interface."""

    async def window_valuations(
        self, symbol_ids: Sequence[SymbolId], window: SellWindow
    ) -> WindowValuations:
        """Score, label and targets per Symbol for the window, from the period the settings
        suggest for it, with the current thresholds. One batch call, one price query; a Symbol
        without prices is absent."""
        ...

    async def current_labels(self) -> Sequence[SymbolLabelView]:
        """The label board: each added Symbol's label for the 1-month window."""
        ...

    async def simulate_gbm(self, request: GbmSimulationRequest) -> GbmSimulationResult:
        """Seeded monthly GBM paths over `request.daily_values`' drift and volatility."""
        ...


__all__ = [
    "SELL_WINDOW_PRESETS",
    "Band",
    "ConsensusProjection",
    "GbmSimulationRequest",
    "GbmSimulationResult",
    "LabelThresholds",
    "ModelId",
    "ModelProjection",
    "NoticeView",
    "PeriodPreset",
    "Projection",
    "SellWindow",
    "SymbolLabelView",
    "TargetSourceProjection",
    "TargetsView",
    "ValuationApi",
    "ValuationLabel",
    "ValuationLabelChanged",
    "ValuationSettingsChanged",
    "WarningView",
    "WindowUnit",
    "WindowValuation",
    "WindowValuations",
]
