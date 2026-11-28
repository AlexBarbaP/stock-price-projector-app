"""PriceBar: one trading day's Adjusted close and, where known, its Quoted close."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class PriceBar:
    day: date
    adjusted_close: Decimal
    """Four decimal places (ADR 0004)."""
    quoted_close: Decimal | None = None
    """The close as quoted that day, four decimal places; None where it is not known."""


def bars_through(bars: Iterable[PriceBar], day: date) -> list[PriceBar]:
    """The bars up to and including `day`: the newest due trading day, never an unfinished one."""
    return [bar for bar in bars if bar.day <= day]
