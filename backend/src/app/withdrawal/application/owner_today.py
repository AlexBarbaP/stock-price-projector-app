"""The owner's today: the Withdrawal year and its months are Amsterdam days."""

from datetime import date
from zoneinfo import ZoneInfo

from app.shared_kernel.clock import Clock

OWNER_ZONE = ZoneInfo("Europe/Amsterdam")
"""The owner's time zone."""


def owner_today(clock: Clock) -> date:
    return clock.now().astimezone(OWNER_ZONE).date()
