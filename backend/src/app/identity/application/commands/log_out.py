"""Command: log out, ending the presented session."""

from app.identity.application.ports.outbound.sessions import SessionRepository
from app.identity.application.tokens import hash_token


class LogOut:
    def __init__(self, sessions: SessionRepository) -> None:
        self._sessions = sessions

    async def __call__(self, token: str | None) -> None:
        """Delete the session with this token, if there is one."""
        if token:
            await self._sessions.delete(hash_token(token))
