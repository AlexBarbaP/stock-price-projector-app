"""Outbound port: one-way password hashing (Argon2id in the adapter)."""

from typing import Protocol


class PasswordHasher(Protocol):
    async def hash(self, password: str) -> str: ...

    async def verify(self, password: str, password_hash: str) -> bool: ...

    async def dummy_hash(self) -> str:
        """A valid hash of no real password, to verify against when no account matches, so
        an unknown identifier costs about as much time as a wrong password."""
        ...
