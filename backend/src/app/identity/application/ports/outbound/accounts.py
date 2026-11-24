"""Outbound port: the store of the single Account."""

from typing import Protocol
from uuid import UUID

from app.identity.domain.account import Account, Identifier


class AccountRepository(Protocol):
    async def exists(self) -> bool:
        """Whether the account has been registered."""
        ...

    async def add(self, account: Account) -> None:
        """Store the account. Raises `RegistrationClosedError` if one already exists,
        including when a concurrent registration won the race."""
        ...

    async def find(self, identifier: Identifier) -> Account | None:
        """The account with this identifier (compared case-insensitively), if any."""
        ...

    async def get(self, account_id: UUID) -> Account | None:
        """The account with this ID, if any."""
        ...

    async def save(self, account: Account) -> None:
        """Store the account's changed state (every changeable column)."""
        ...
