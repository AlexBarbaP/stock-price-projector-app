"""Argon2id `PasswordHasher` adapter (pwdlib) with the OWASP minimum parameters."""

import asyncio
import secrets

from pwdlib.exceptions import HashVerificationError
from pwdlib.hashers.argon2 import Argon2Hasher

# OWASP Password Storage Cheat Sheet: Argon2id, m=19 MiB, t=2, p=1.
OWASP_MEMORY_COST_KIB = 19456
OWASP_TIME_COST = 2
OWASP_PARALLELISM = 1


class Argon2idPasswordHasher:
    def __init__(self) -> None:
        self._hasher = Argon2Hasher(
            time_cost=OWASP_TIME_COST,
            memory_cost=OWASP_MEMORY_COST_KIB,
            parallelism=OWASP_PARALLELISM,
        )
        self._dummy_hash: str | None = None

    async def hash(self, password: str) -> str:
        """Argon2id is CPU and memory heavy: run it in a worker thread, not on the event loop."""
        return await asyncio.to_thread(self._hasher.hash, password)

    async def verify(self, password: str, password_hash: str) -> bool:
        return await asyncio.to_thread(self._verify, password, password_hash)

    def _verify(self, password: str, password_hash: str) -> bool:
        try:
            return self._hasher.verify(password, password_hash)
        except HashVerificationError:
            return False

    async def dummy_hash(self) -> str:
        """Same parameters as real hashes, of a random secret nobody knows. Made once, lazily."""
        if self._dummy_hash is None:
            self._dummy_hash = await self.hash(secrets.token_urlsafe(32))
        return self._dummy_hash
