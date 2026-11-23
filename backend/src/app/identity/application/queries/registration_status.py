"""Query: is registration still open?"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class RegistrationStatus:
    open: bool


class RegistrationStatusReader(Protocol):
    async def exists(self) -> bool:
        """Whether the account has been registered."""
        ...


class GetRegistrationStatus:
    def __init__(self, reader: RegistrationStatusReader) -> None:
        self._reader = reader

    async def __call__(self) -> RegistrationStatus:
        return RegistrationStatus(open=not await self._reader.exists())
