"""The owner's time zone, shared by the portfolio commands and queries."""

from zoneinfo import ZoneInfo

# Portfolio's own alias of the zone marketdata defines (`trading_calendar.AMSTERDAM`): the
# application layer may not import marketdata internals or `app.platform`, and the shared kernel
# takes no new member without an ADR, so the zone name stays here, deliberately.
OWNER_ZONE = ZoneInfo("Europe/Amsterdam")
"""The owner's time zone: "today" and the price date are Amsterdam days, as the owner enters
trade dates and the brokers export them (the Clock's `today()` is the UTC date)."""
