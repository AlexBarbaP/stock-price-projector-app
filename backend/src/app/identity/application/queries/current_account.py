"""Query: the identifier of the account a live session belongs to (for the shell)."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True)
class CurrentAccount:
    identifier: str


class AccountIdentifierReader(Protocol):
    async def identifier_of(self, account_id: UUID) -> str | None:
        """The identifier as entered at registration, or None if no such account."""
        ...


class GetCurrentAccount:
    def __init__(self, reader: AccountIdentifierReader) -> None:
        self._reader = reader

    async def __call__(self, account_id: UUID) -> CurrentAccount | None:
        identifier = await self._reader.identifier_of(account_id)
        return None if identifier is None else CurrentAccount(identifier)
