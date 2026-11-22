"""ID generator port. Adapters live in `app.platform.ids`."""

from typing import Protocol
from uuid import UUID


class IdGenerator(Protocol):
    def new_id(self) -> UUID: ...
