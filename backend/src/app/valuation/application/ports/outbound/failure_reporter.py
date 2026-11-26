"""Outbound port: report an unexpected failure to the owner (adapter over Notifications)."""

from typing import Protocol


class FailureReporter(Protocol):
    async def report(self, exc: BaseException, source: str, reference_id: str) -> None:
        """Raise or count the "Unexpected error" notification for `exc`; never raises. `source`
        names the job, never an exception message."""
        ...
