"""Outbound port: the store of the single Account."""

from typing import Protocol

from app.identity.domain.account import Account


class AccountRepository(Protocol):
    async def exists(self) -> bool:
        """Whether the account has been registered."""
        ...

    async def add(self, account: Account) -> None:
        """Store the account. Raises `RegistrationClosedError` if one already exists,
        including when a concurrent registration won the race."""
        ...
