"""SQLAlchemy adapters for the Account: the repository and the registration-status reader."""

from uuid import UUID

from sqlalchemy import exists, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.identity.adapters.outbound.tables import AccountRow
from app.identity.application.errors import RegistrationClosedError
from app.identity.domain.account import Account, Identifier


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

    async def find(self, identifier: Identifier) -> Account | None:
        row = await self._session.scalar(
            select(AccountRow).where(AccountRow.normalised_identifier == identifier.normalised)
        )
        return _account(row)

    async def get(self, account_id: UUID) -> Account | None:
        return _account(await self._session.get(AccountRow, account_id))

    async def save(self, account: Account) -> None:
        await self._session.execute(
            update(AccountRow)
            .where(AccountRow.id == account.id)
            .values(
                identifier=account.identifier.value,
                normalised_identifier=account.identifier.normalised,
                password_hash=account.password_hash,
                created_at=account.created_at,
            )
        )


def _account(row: AccountRow | None) -> Account | None:
    if row is None:
        return None
    identifier = Identifier.restore(row.identifier, row.normalised_identifier)
    return Account(row.id, identifier, row.password_hash, row.created_at)


class SqlAccountIdentifierReader:
    """`AccountIdentifierReader` projection: the identifier column only."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def identifier_of(self, account_id: UUID) -> str | None:
        return await self._session.scalar(
            select(AccountRow.identifier).where(AccountRow.id == account_id)
        )


class SqlRegistrationStatusReader:
    """`RegistrationStatusReader` projection: one EXISTS query."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def exists(self) -> bool:
        return await _account_exists(self._session)
