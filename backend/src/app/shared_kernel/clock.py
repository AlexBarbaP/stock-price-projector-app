"""Clock port. Adapters (system, fixed) live outside the kernel, in app.platform."""

from datetime import date, datetime
from typing import Protocol


class Clock(Protocol):
    def now(self) -> datetime:
        """Current instant as a timezone-aware UTC datetime."""
        ...

    def today(self) -> date:
        """Current calendar date (UTC)."""
        ...
