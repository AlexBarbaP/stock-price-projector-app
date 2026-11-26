"""Outbound port: today's 1-month valuations from `valuation` (adapter over `ValuationApi`)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.withdrawal.domain.portfolio_label import LabelThresholds, ValuationLabel


@dataclass(frozen=True, slots=True)
class EtfValuation:
    """Score and label come together or not at all; `high_target` is unrounded, in EUR, and
    None when absent or not in EUR (so the ETF is skipped as `no-limit-price`)."""

    score: int | None
    label: ValuationLabel | None
    high_target: Money | None


@dataclass(frozen=True, slots=True)
class OneMonthValuations:
    """`items` has no entry for a Symbol without a valuation."""

    items: Mapping[SymbolId, EtfValuation]
    thresholds: LabelThresholds


class ValuationReader(Protocol):
    async def one_month(self, symbol_ids: Sequence[SymbolId]) -> OneMonthValuations:
        """The 1-month sell window valuations of the Symbols, one batch call."""
        ...
