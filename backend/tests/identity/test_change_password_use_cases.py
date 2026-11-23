"""Seam 2: the ChangePassword use case with in-memory fakes."""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import pytest

from app.identity.application.commands.change_password import ChangePassword
from app.identity.application.commands.log_in import LogIn
from app.identity.application.commands.register_account import RegisterAccount
from app.identity.application.errors import WrongCredentialsError, WrongCurrentPasswordError
from app.identity.application.tokens import hash_token
from app.identity.domain.account import Identifier, PasswordPolicyError
from app.identity.domain.session import IDLE_TIMEOUT, Session
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from tests.identity.fakes import FakeHasher, InMemoryAccounts, InMemorySessions, SequentialTokens

NOW = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)
OLD = "o" * 12
NEW = "n" * 12


@dataclass
class World:
    accounts: InMemoryAccounts
    sessions: InMemorySessions
    log_in: LogIn
    change_password: ChangePassword


@pytest.fixture
async def world() -> World:
    clock = FixedClock(NOW)
    accounts = InMemoryAccounts()
    sessions = InMemorySessions()
    hasher = FakeHasher()
    await RegisterAccount(accounts, hasher, clock, SequentialIdGenerator())("Owner", OLD)
    return World(
        accounts,
        sessions,
        LogIn(accounts, sessions, hasher, SequentialTokens(), clock, IDLE_TIMEOUT),
        ChangePassword(accounts, sessions, hasher),
    )


async def _account_id(world: World) -> UUID:
    account = await world.accounts.find(Identifier("owner"))
    assert account is not None
    return account.id


async def test_the_new_password_replaces_the_old_one(world: World):
    current = await world.log_in("owner", OLD)

    await world.change_password(await _account_id(world), current, OLD, NEW)

    assert await world.log_in("owner", NEW)
    with pytest.raises(WrongCredentialsError):
        await world.log_in("owner", OLD)


async def test_a_wrong_current_password_is_refused_and_changes_nothing(world: World):
    current = await world.log_in("owner", OLD)
    other = await world.log_in("owner", OLD)

    with pytest.raises(WrongCurrentPasswordError):
        await world.change_password(await _account_id(world), current, OLD + "x", NEW)

    assert await world.log_in("owner", OLD, other)
    assert hash_token(current) in world.sessions.rows


async def test_the_password_policy_applies_to_the_new_password(world: World):
    current = await world.log_in("owner", OLD)

    with pytest.raises(PasswordPolicyError):
        await world.change_password(await _account_id(world), current, OLD, "short")

    assert await world.log_in("owner", OLD)


async def test_other_sessions_are_removed_and_the_current_one_kept(world: World):
    other = await world.log_in("owner", OLD)
    current = await world.log_in("owner", OLD)
    account_id = await _account_id(world)
    foreign = Session.start("foreign-hash", UUID(int=999), NOW)
    await world.sessions.add(foreign)

    await world.change_password(account_id, current, OLD, NEW)

    assert hash_token(current) in world.sessions.rows
    assert hash_token(other) not in world.sessions.rows
    assert "foreign-hash" in world.sessions.rows
