"""Integration: the SQLAlchemy AccountRepository against the Postgres container."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.identity.adapters.outbound.accounts import SqlAccountRepository
from app.identity.application.errors import RegistrationClosedError
from app.identity.domain.account import Account, Identifier

CREATED = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)


def account(n: int, identifier: str = "Owner@Example.com") -> Account:
    return Account(UUID(int=n), Identifier(identifier), "$argon2id$fake", CREATED)


@pytest.fixture
def sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def test_add_then_exists(sessions: async_sessionmaker[AsyncSession]):
    async with sessions() as s, s.begin():
        repo = SqlAccountRepository(s)
        assert await repo.exists() is False
        await repo.add(account(1))
    async with sessions() as s:
        assert await SqlAccountRepository(s).exists() is True


@pytest.mark.parametrize("identifier", ["owner@example.com", "someone-else"])
async def test_the_database_holds_at_most_one_account(
    sessions: async_sessionmaker[AsyncSession], identifier: str
):
    """The use case checks first; this is the constraint that backs it when two race."""
    async with sessions() as s, s.begin():
        await SqlAccountRepository(s).add(account(1))
    async with sessions() as s, s.begin():
        with pytest.raises(RegistrationClosedError):
            await SqlAccountRepository(s).add(account(2, identifier))
