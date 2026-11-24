"""Command: change the account's password, ending every other session.

The command changes one aggregate, the Account. Deleting the other sessions is the
SessionRepository's set-based cleanup, not a change to loaded Session aggregates.
"""

from uuid import UUID

from app.identity.application.errors import WrongCurrentPasswordError
from app.identity.application.ports.outbound.accounts import AccountRepository
from app.identity.application.ports.outbound.password_hasher import PasswordHasher
from app.identity.application.ports.outbound.sessions import SessionRepository
from app.identity.application.tokens import hash_token
from app.identity.domain.account import PasswordPolicy


class ChangePassword:
    def __init__(
        self,
        accounts: AccountRepository,
        sessions: SessionRepository,
        hasher: PasswordHasher,
    ) -> None:
        self._accounts = accounts
        self._sessions = sessions
        self._hasher = hasher

    async def __call__(
        self,
        account_id: UUID,
        current_token: str,
        current_password: str,
        new_password: str,
    ) -> None:
        """Raises `WrongCurrentPasswordError` or `PasswordPolicyError`; nothing changes then."""
        account = await self._accounts.get(account_id)
        if (
            account is None
            or len(current_password) > PasswordPolicy.MAX_LENGTH  # bound the hashing work
            or not await self._hasher.verify(current_password, account.password_hash)
        ):
            raise WrongCurrentPasswordError
        PasswordPolicy.check(new_password)
        await self._accounts.save(account.change_password(await self._hasher.hash(new_password)))
        await self._sessions.delete_all_except(account_id, hash_token(current_token))
