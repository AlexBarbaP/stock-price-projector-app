"""SQLAlchemy adapters for the Account: the repository and the registration-status reader."""

from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity.adapters.outbound.tables import AccountRow
from app.identity.application.errors import RegistrationClosedError
from app.identity.domain.account import Account


async def _account_exists(session: AsyncSession) -> bool:
    return bool(await session.scalar(select(exists().select_from(AccountRow))))


class SqlAccountRepository:
    """`AccountRepository` on the request's session. Never commits (the inbound adapter does)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def exists(self) -> bool:
        return await _account_exists(self._session)

    async def add(self, account: Account) -> None:
        row = AccountRow(
            id=account.id,
            identifier=account.identifier.value,
            normalised_identifier=account.identifier.normalised,
            password_hash=account.password_hash,
            created_at=account.created_at,
        )
        try:
            # A savepoint keeps the request's transaction usable when the insert loses a race.
            async with self._session.begin_nested():
                self._session.add(row)
        except IntegrityError as e:
            raise RegistrationClosedError from e


class SqlRegistrationStatusReader:
    """`RegistrationStatusReader` projection: one EXISTS query."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def exists(self) -> bool:
        return await _account_exists(self._session)
