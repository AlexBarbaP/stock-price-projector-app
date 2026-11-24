"""Holding: one Symbol's position derived from its ledger, unrounded (spec 04, Grill Decision 1)."""

from dataclasses import dataclass
from decimal import Decimal

from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class Holding:
    symbol_id: SymbolId
    shares: Decimal
    average_cost: Money
    cost_basis: Money
    realized_gain: Money
    dividends: Money
    fees_paid: Money
