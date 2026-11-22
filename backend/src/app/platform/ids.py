"""ID generator port (application-level, deliberately not in the shared kernel) and adapters."""

import uuid
from typing import Protocol
from uuid import UUID


class IdGenerator(Protocol):
    def new_id(self) -> UUID: ...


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
