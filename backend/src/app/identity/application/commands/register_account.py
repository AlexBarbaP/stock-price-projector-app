"""Command: register the single account."""

from app.identity.application.errors import RegistrationClosedError
from app.identity.application.ports.outbound.accounts import AccountRepository
from app.identity.application.ports.outbound.password_hasher import PasswordHasher
from app.identity.domain.account import Account, Identifier, PasswordPolicy
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock


class RegisterAccount:
    def __init__(
        self,
        accounts: AccountRepository,
        hasher: PasswordHasher,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._accounts = accounts
        self._hasher = hasher
        self._clock = clock
        self._ids = ids

    async def __call__(self, identifier: str, password: str) -> None:
        """Raises `InvalidIdentifierError`, `PasswordPolicyError` or `RegistrationClosedError`."""
        if await self._accounts.exists():
            raise RegistrationClosedError  # before input checks: closed beats invalid
        checked = Identifier(identifier)
        PasswordPolicy.check(password)
        account = Account(
            id=self._ids.new_id(),
            identifier=checked,
            password_hash=await self._hasher.hash(password),
            created_at=self._clock.now(),
        )
        await self._accounts.add(account)
