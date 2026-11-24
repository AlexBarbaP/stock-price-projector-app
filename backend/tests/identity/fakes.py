"""In-memory fakes for the identity outbound ports (seam 2)."""

from datetime import datetime
from uuid import UUID

from app.identity.application.errors import RegistrationClosedError
from app.identity.domain.account import Account, Identifier
from app.identity.domain.session import Session


class InMemoryAccounts:
    """Fake `AccountRepository` and `RegistrationStatusReader`: at most one account."""

    def __init__(self) -> None:
        self.accounts: list[Account] = []

    async def exists(self) -> bool:
        return bool(self.accounts)

    async def add(self, account: Account) -> None:
        if self.accounts:
            raise RegistrationClosedError
        self.accounts.append(account)

    async def find(self, identifier: Identifier) -> Account | None:
        return next((a for a in self.accounts if a.identifier == identifier), None)

    async def get(self, account_id: UUID) -> Account | None:
        return next((a for a in self.accounts if a.id == account_id), None)

    async def save(self, account: Account) -> None:
        self.accounts = [account if a.id == account.id else a for a in self.accounts]


class FakeHasher:
    """Reversible fake `PasswordHasher`; never used outside tests."""

    async def hash(self, password: str) -> str:
        return f"fake${password[::-1]}"

    async def verify(self, password: str, password_hash: str) -> bool:
        return password_hash == await self.hash(password)

    async def dummy_hash(self) -> str:
        return "fake$dummy"


class CountingHasher(FakeHasher):
    """`FakeHasher` that records which hashes were verified."""

    def __init__(self) -> None:
        self.verified: list[str] = []

    async def verify(self, password: str, password_hash: str) -> bool:
        self.verified.append(password_hash)
        return await super().verify(password, password_hash)


class InMemorySessions:
    """Fake `SessionRepository`, keyed by token hash. Stores copies, like a database."""

    def __init__(self) -> None:
        self.rows: dict[str, tuple[UUID, datetime, datetime]] = {}

    @staticmethod
    def _row(session: Session) -> tuple[UUID, datetime, datetime]:
        return (session.account_id, session.created_at, session.last_seen_at)

    async def get(self, token_hash: str) -> Session | None:
        row = self.rows.get(token_hash)
        if row is None:
            return None
        account_id, created_at, last_seen_at = row
        return Session(token_hash, account_id, created_at, last_seen_at)

    async def add(self, session: Session) -> None:
        self.rows[session.token_hash] = self._row(session)

    async def save(self, session: Session) -> None:
        self.rows[session.token_hash] = self._row(session)

    async def delete(self, token_hash: str) -> None:
        self.rows.pop(token_hash, None)

    async def delete_idle_since(self, cutoff: datetime) -> int:
        idle = [h for h, (_, _, seen) in self.rows.items() if seen < cutoff]
        for h in idle:
            del self.rows[h]
        return len(idle)

    async def delete_all_except(self, account_id: UUID, current: str) -> int:
        others = [h for h, (a, _, _) in self.rows.items() if a == account_id and h != current]
        for h in others:
            del self.rows[h]
        return len(others)


class SequentialTokens:
    """Fake `TokenGenerator`: token-1, token-2, ... deterministic per instance."""

    def __init__(self) -> None:
        self._n = 0

    def new_token(self) -> str:
        self._n += 1
        return f"token-{self._n}"
