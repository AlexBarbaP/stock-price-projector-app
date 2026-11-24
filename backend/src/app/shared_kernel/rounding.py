"""Rounding policy (ADR 0004). Pure functions; stdlib only.

Rounding happens once, at the boundary when a value is stored or shown. All
modes are ROUND_HALF_EVEN (banker's rounding).
"""

import math
from decimal import ROUND_HALF_EVEN, Decimal

MONEY_DP = 2
PRICE_DP = 4
QUANTITY_DP = 6
PERCENT_DP = 2

_MONEY_QUANTUM = Decimal(1).scaleb(-MONEY_DP)
_PRICE_QUANTUM = Decimal(1).scaleb(-PRICE_DP)
_QUANTITY_QUANTUM = Decimal(1).scaleb(-QUANTITY_DP)
_PERCENT_QUANTUM = Decimal(1).scaleb(-PERCENT_DP)


def round_money(value: Decimal) -> Decimal:
    return value.quantize(_MONEY_QUANTUM, rounding=ROUND_HALF_EVEN)


def round_price(value: Decimal) -> Decimal:
    return value.quantize(_PRICE_QUANTUM, rounding=ROUND_HALF_EVEN)


def round_quantity(value: Decimal) -> Decimal:
    return value.quantize(_QUANTITY_QUANTUM, rounding=ROUND_HALF_EVEN)


def round_percent(value: Decimal) -> Decimal:
    return value.quantize(_PERCENT_QUANTUM, rounding=ROUND_HALF_EVEN)


def from_model_float(x: float) -> Decimal:
    """The single float -> Decimal boundary converter.

    Uses the shortest round-trip repr of the float (``Decimal(repr(x))``), so
    0.1 becomes Decimal("0.1") rather than its 55-digit binary expansion.
    Callers round afterwards with the functions above.
    """
    if not isinstance(x, float):
        raise TypeError(f"from_model_float expects float, got {type(x).__name__}")
    if not math.isfinite(x):
        raise ValueError("model value must be finite")
    return Decimal(repr(x))
