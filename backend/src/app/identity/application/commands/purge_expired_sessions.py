"""Command: delete every expired session (run at app startup; login purges too)."""

from datetime import timedelta

from app.identity.application.ports.outbound.sessions import SessionRepository
from app.shared_kernel.clock import Clock


class PurgeExpiredSessions:
    def __init__(self, sessions: SessionRepository, clock: Clock, idle_timeout: timedelta) -> None:
        self._sessions = sessions
        self._clock = clock
        self._idle_timeout = idle_timeout

    async def __call__(self) -> int:
        """Return how many sessions were deleted."""
        return await self._sessions.delete_idle_since(self._clock.now() - self._idle_timeout)
