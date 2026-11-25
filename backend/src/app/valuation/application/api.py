"""Published application interface of the valuation module.

Other modules may import only this file. The use-case facade lands with later tickets; the
value objects below are re-exported for specs 10, 11 and 12.
"""

from typing import Protocol

from app.valuation.domain.sell_window import SellWindow, WindowUnit
from app.valuation.domain.valuation import LabelThresholds, ValuationLabel

SELL_WINDOW_PRESETS: tuple[SellWindow, ...] = SellWindow.PRESETS
"""The sell window presets 1M, 3M, 6M, 1Y, 2Y, 5Y (spec 12 precomputes exactly these)."""


class ValuationApi(Protocol):
    """Placeholder for the valuation module's published interface."""


__all__ = [
    "SELL_WINDOW_PRESETS",
    "LabelThresholds",
    "SellWindow",
    "ValuationApi",
    "ValuationLabel",
    "WindowUnit",
]
