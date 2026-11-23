"""Outbound port: the store of Sessions, keyed by token hash."""

from datetime import datetime
from typing import Protocol

from app.identity.domain.session import Session


class SessionRepository(Protocol):
    async def get(self, token_hash: str) -> Session | None: ...

    async def add(self, session: Session) -> None: ...

    async def save(self, session: Session) -> None:
        """Store the session's new last-seen-at."""
        ...

    async def delete(self, token_hash: str) -> None:
        """Delete the session if it exists."""
        ...

    async def delete_idle_since(self, cutoff: datetime) -> int:
        """Delete every session last seen before `cutoff`; return how many."""
        ...
