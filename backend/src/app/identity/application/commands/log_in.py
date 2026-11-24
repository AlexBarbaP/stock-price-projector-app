"""Command: log in with identifier and password, starting a fresh Session."""

from datetime import timedelta

from app.identity.application.errors import WrongCredentialsError
from app.identity.application.ports.outbound.accounts import AccountRepository
from app.identity.application.ports.outbound.password_hasher import PasswordHasher
from app.identity.application.ports.outbound.sessions import SessionRepository
from app.identity.application.tokens import hash_token
from app.identity.domain.account import (
    Account,
    Identifier,
    InvalidIdentifierError,
    PasswordPolicy,
)
from app.identity.domain.session import Session
from app.ports.tokens import TokenGenerator
from app.shared_kernel.clock import Clock


class LogIn:
    def __init__(
        self,
        accounts: AccountRepository,
        sessions: SessionRepository,
        hasher: PasswordHasher,
        tokens: TokenGenerator,
        clock: Clock,
        idle_timeout: timedelta,
    ) -> None:
        self._accounts = accounts
        self._sessions = sessions
        self._hasher = hasher
        self._tokens = tokens
        self._clock = clock
        self._idle_timeout = idle_timeout

    async def __call__(
        self, identifier: str, password: str, presented_token: str | None = None
    ) -> str:
        """Start a new session and return its token. Raises `WrongCredentialsError`.

        Credentials are verified first; only then is a session presented with the request
        deleted (a fresh session at every login) and expired sessions purged. A failed login
        changes nothing.
        """
        now = self._clock.now()
        account = await self._verified_account(identifier, password)
        if presented_token:
            await self._sessions.delete(hash_token(presented_token))
        await self._sessions.delete_idle_since(now - self._idle_timeout)
        token = self._tokens.new_token()
        await self._sessions.add(Session.start(hash_token(token), account.id, now))
        return token

    async def _verified_account(self, identifier: str, password: str) -> Account:
        if len(password) > PasswordPolicy.MAX_LENGTH:
            raise WrongCredentialsError  # no account has such a password; bound the work
        try:
            account = await self._accounts.find(Identifier(identifier))
        except InvalidIdentifierError:
            account = None
        if account is None:
            await self._hasher.verify(password, await self._hasher.dummy_hash())
            raise WrongCredentialsError
        if not await self._hasher.verify(password, account.password_hash):
            raise WrongCredentialsError
        return account
