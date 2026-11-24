"""PriceBar: one trading day's adjusted close."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class PriceBar:
    day: date
    adjusted_close: Decimal
    """Four decimal places (ADR 0004)."""
