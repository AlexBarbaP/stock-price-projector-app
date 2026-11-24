"""Outbound port: the daily provider request budget (ticket 08)."""

from datetime import date
from typing import Protocol


class RequestBudget(Protocol):
    async def try_consume(self, day: date) -> bool:
        """Count one provider call against `day`; False (and nothing counted) when the day's
        budget is spent. Atomic and durable: the count survives a restart."""
        ...
