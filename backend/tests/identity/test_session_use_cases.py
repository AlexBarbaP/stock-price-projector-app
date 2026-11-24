"""Seam 2: the session use cases with in-memory fakes and a fixed Clock."""

from datetime import UTC, datetime, timedelta

import pytest

from app.identity.application.commands.authenticate_session import (
    AuthenticateSession,
    NoSession,
)
from app.identity.application.commands.log_in import LogIn
from app.identity.application.commands.log_out import LogOut
from app.identity.application.commands.purge_expired_sessions import PurgeExpiredSessions
from app.identity.application.commands.register_account import RegisterAccount
from app.identity.application.errors import WrongCredentialsError
from app.identity.application.tokens import hash_token
from app.identity.domain.session import IDLE_TIMEOUT
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from tests.identity.fakes import (
    CountingHasher,
    FakeHasher,
    InMemoryAccounts,
    InMemorySessions,
    SequentialTokens,
)

NOW = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)
PASSWORD = "x" * 12


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(NOW)


@pytest.fixture
def sessions() -> InMemorySessions:
    return InMemorySessions()


@pytest.fixture
async def log_in(clock: FixedClock, sessions: InMemorySessions) -> LogIn:
    accounts = InMemoryAccounts()
    hasher = FakeHasher()
    await RegisterAccount(accounts, hasher, clock, SequentialIdGenerator())("Owner", PASSWORD)
    return LogIn(accounts, sessions, hasher, SequentialTokens(), clock, IDLE_TIMEOUT)


@pytest.fixture
def authenticate(clock: FixedClock, sessions: InMemorySessions) -> AuthenticateSession:
    return AuthenticateSession(sessions, clock, IDLE_TIMEOUT)


async def test_the_idle_timeout_is_thirty_minutes():
    assert timedelta(minutes=30) == IDLE_TIMEOUT


async def test_a_session_idle_for_29_59_is_accepted(
    log_in: LogIn, authenticate: AuthenticateSession, clock: FixedClock
):
    token = await log_in("owner", PASSWORD)
    clock.advance(timedelta(minutes=29, seconds=59))

    account_id = await authenticate(token)

    assert not isinstance(account_id, NoSession)


async def test_a_session_idle_for_30_01_is_rejected_and_deleted(
    log_in: LogIn,
    authenticate: AuthenticateSession,
    clock: FixedClock,
    sessions: InMemorySessions,
):
    token = await log_in("owner", PASSWORD)
    clock.advance(timedelta(minutes=30, seconds=1))

    assert await authenticate(token) is NoSession.EXPIRED
    assert sessions.rows == {}
    assert await authenticate(token) is NoSession.MISSING


async def test_activity_extends_the_session(
    log_in: LogIn, authenticate: AuthenticateSession, clock: FixedClock
):
    token = await log_in("owner", PASSWORD)
    clock.advance(timedelta(minutes=29))
    first = await authenticate(token)
    clock.advance(timedelta(minutes=29))

    assert await authenticate(token) == first
    assert not isinstance(first, NoSession)


@pytest.mark.parametrize("token", [None, "", "never-issued"])
async def test_no_or_unknown_token_is_no_session(
    authenticate: AuthenticateSession, token: str | None
):
    assert await authenticate(token) is NoSession.MISSING


async def test_every_login_creates_a_new_token(log_in: LogIn, sessions: InMemorySessions):
    first = await log_in("owner", PASSWORD)
    second = await log_in("OWNER", PASSWORD)

    assert first != second
    assert set(sessions.rows) == {hash_token(first), hash_token(second)}


async def test_the_store_holds_the_token_hash_not_the_token(
    log_in: LogIn, sessions: InMemorySessions
):
    token = await log_in("owner", PASSWORD)

    assert token not in sessions.rows
    assert hash_token(token) in sessions.rows


async def test_a_session_presented_at_login_is_deleted(
    log_in: LogIn, authenticate: AuthenticateSession, sessions: InMemorySessions
):
    old = await log_in("owner", PASSWORD)
    new = await log_in("owner", PASSWORD, presented_token=old)

    assert await authenticate(old) is NoSession.MISSING
    assert set(sessions.rows) == {hash_token(new)}


async def test_login_purges_expired_sessions(
    log_in: LogIn, clock: FixedClock, sessions: InMemorySessions
):
    stale = await log_in("owner", PASSWORD)
    clock.advance(timedelta(minutes=20))
    live = await log_in("owner", PASSWORD)
    clock.advance(timedelta(minutes=10, seconds=1))

    fresh = await log_in("owner", PASSWORD)

    assert hash_token(stale) not in sessions.rows
    assert set(sessions.rows) == {hash_token(live), hash_token(fresh)}


@pytest.mark.parametrize(
    ("identifier", "password"),
    [
        ("owner", "y" * 12),
        ("someone-else", PASSWORD),
        ("no", PASSWORD),
        ("owner", "x" * 1025),
    ],
)
async def test_wrong_credentials_are_refused_without_a_session(
    log_in: LogIn, sessions: InMemorySessions, identifier: str, password: str
):
    with pytest.raises(WrongCredentialsError):
        await log_in(identifier, password)
    assert sessions.rows == {}


async def test_an_unknown_identifier_still_verifies_a_password(clock: FixedClock):
    """Similar timing: an unknown identifier costs a hash verification too."""
    hasher = CountingHasher()
    log_in = LogIn(
        InMemoryAccounts(), InMemorySessions(), hasher, SequentialTokens(), clock, IDLE_TIMEOUT
    )
    with pytest.raises(WrongCredentialsError):
        await log_in("owner", PASSWORD)
    assert hasher.verified == [await hasher.dummy_hash()]


async def test_log_out_ends_the_session(
    log_in: LogIn, authenticate: AuthenticateSession, sessions: InMemorySessions
):
    token = await log_in("owner", PASSWORD)
    other = await log_in("owner", PASSWORD)

    await LogOut(sessions)(token)

    assert await authenticate(token) is NoSession.MISSING
    assert set(sessions.rows) == {hash_token(other)}


@pytest.mark.parametrize("token", [None, "never-issued"])
async def test_log_out_without_a_live_session_is_harmless(
    sessions: InMemorySessions, token: str | None
):
    await LogOut(sessions)(token)


async def test_purge_deletes_only_expired_sessions(
    log_in: LogIn, clock: FixedClock, sessions: InMemorySessions
):
    await log_in("owner", PASSWORD)
    clock.advance(timedelta(minutes=1))
    live = await log_in("owner", PASSWORD)
    clock.advance(timedelta(minutes=29, seconds=30))

    assert await PurgeExpiredSessions(sessions, clock, IDLE_TIMEOUT)() == 1
    assert set(sessions.rows) == {hash_token(live)}


async def test_a_failed_login_changes_nothing_even_without_a_rollback(
    log_in: LogIn, clock: FixedClock, sessions: InMemorySessions
):
    presented = await log_in("owner", PASSWORD)
    clock.advance(timedelta(minutes=31))  # the presented session is now idle past the timeout
    before = dict(sessions.rows)

    with pytest.raises(WrongCredentialsError):
        await log_in("owner", "wrong-password-1", presented)

    assert sessions.rows == before
