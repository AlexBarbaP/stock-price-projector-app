"""Argon2id `PasswordHasher` adapter (pwdlib) with the OWASP minimum parameters."""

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

    def hash(self, password: str) -> str:
        return self._hasher.hash(password)

    def verify(self, password: str, password_hash: str) -> bool:
        try:
            return self._hasher.verify(password, password_hash)
        except HashVerificationError:
            return False
