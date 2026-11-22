"""ID generator adapters. The port is `app.ports.ids.IdGenerator`."""

import uuid
from uuid import UUID

from app.ports.ids import IdGenerator

__all__ = ["IdGenerator", "SequentialIdGenerator", "Uuid7Generator"]


class Uuid7Generator:
    """Production adapter: time-ordered UUIDv7 (stdlib uuid.uuid7, Python 3.14)."""

    def new_id(self) -> UUID:
        return uuid.uuid7()


class SequentialIdGenerator:
    """Test fake: UUID(int=1), UUID(int=2), ... deterministic per instance."""

    def __init__(self) -> None:
        self._n = 0

    def new_id(self) -> UUID:
        self._n += 1
        return UUID(int=self._n)
