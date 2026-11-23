"""Command: check the session a request presents, and record its activity.

A command, not a query: a live session is touched and an expired one is deleted.
"""

from datetime import timedelta
from enum import Enum
from uuid import UUID

from app.identity.application.ports.outbound.sessions import SessionRepository
from app.identity.application.tokens import hash_token
from app.shared_kernel.clock import Clock


class NoSession(Enum):
    """Why a request has no live session. The HTTP answer is the same for both."""

    MISSING = "missing"  # no token, or no session with that token
    EXPIRED = "expired"  # idle for longer than the timeout (now deleted)


class AuthenticateSession:
    def __init__(self, sessions: SessionRepository, clock: Clock, idle_timeout: timedelta) -> None:
        self._sessions = sessions
        self._clock = clock
        self._idle_timeout = idle_timeout

    async def __call__(self, token: str | None) -> UUID | NoSession:
        """The account ID of the live session, or why there is none."""
        if not token:
            return NoSession.MISSING
        session = await self._sessions.get(hash_token(token))
        if session is None:
            return NoSession.MISSING
        now = self._clock.now()
        if session.is_expired(now, self._idle_timeout):
            await self._sessions.delete(session.token_hash)
            return NoSession.EXPIRED
        session.touch(now)
        await self._sessions.save(session)
        return session.account_id
