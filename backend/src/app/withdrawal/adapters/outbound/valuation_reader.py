"""`ValuationReader` over `valuation`'s published `ValuationApi`: the 1-month sell window,
labels and thresholds mapped by value onto the withdrawal domain's own types (ADR 0049)."""

from collections.abc import Sequence

from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.api import SellWindow, ValuationApi, WindowValuation
from app.valuation.application.api import ValuationLabel as SourceLabel
from app.withdrawal.application.ports.outbound.valuation_reader import (
    EtfValuation,
    OneMonthValuations,
)
from app.withdrawal.domain.plan import EUR
from app.withdrawal.domain.portfolio_label import LabelThresholds, ValuationLabel

ONE_MONTH = SellWindow.months(1)


def label_of(label: SourceLabel) -> ValuationLabel:
    return ValuationLabel(label.value)


def _valuation(v: WindowValuation) -> EtfValuation:
    scored = v.score is not None and v.label is not None
    high = v.high_target
    return EtfValuation(
        score=v.score if scored else None,
        label=label_of(v.label) if scored and v.label is not None else None,
        # A limit price in another currency cannot be placed as a euro order: no-limit-price.
        high_target=high if high is not None and high.currency == EUR else None,
    )


class ValuationApiReader:
    def __init__(self, valuation: ValuationApi) -> None:
        self._valuation = valuation

    async def one_month(self, symbol_ids: Sequence[SymbolId]) -> OneMonthValuations:
        result = await self._valuation.window_valuations(symbol_ids, ONE_MONTH)
        thresholds = LabelThresholds(result.thresholds.lower, result.thresholds.upper)
        return OneMonthValuations({s: _valuation(v) for s, v in result.items.items()}, thresholds)
