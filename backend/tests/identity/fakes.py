"""In-memory fakes for the identity outbound ports (seam 2)."""

from app.identity.application.errors import RegistrationClosedError
from app.identity.domain.account import Account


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


class FakeHasher:
    """Reversible fake `PasswordHasher`; never used outside tests."""

    def hash(self, password: str) -> str:
        return f"fake${password[::-1]}"

    def verify(self, password: str, password_hash: str) -> bool:
        return password_hash == self.hash(password)
