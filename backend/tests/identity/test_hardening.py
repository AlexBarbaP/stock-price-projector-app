"""Hardening of the identity module (task 08): small behaviours that were left loose."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.identity.adapters.outbound.accounts import SqlAccountRepository
from app.identity.domain.account import Account, Identifier
from app.identity.domain.session import IDLE_TIMEOUT, Session
from app.platform.settings import Settings
from app.shared_kernel.errors import InvalidValueError

NOW = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)
REGISTER = "/api/v1/auth/register"
SESSION = "/api/v1/auth/session"
LOGIN = "/api/v1/auth/login"
PASSWORD = "plain-" + "text-secret-1"


def test_the_idle_timeout_setting_defaults_from_the_domain():
    settings = Settings(db_password="test")
    assert settings.session_idle_timeout_seconds == IDLE_TIMEOUT.total_seconds()


@pytest.mark.parametrize("which", ["created_at", "last_seen_at"])
def test_a_session_rejects_naive_datetimes_with_a_domain_error(which: str):
    naive = datetime(2026, 11, 23, 9, 30)
    aware = NOW
    created = naive if which == "created_at" else aware
    seen = naive if which == "last_seen_at" else aware
    with pytest.raises(InvalidValueError, match="timezone-aware"):
        Session("hash", UUID(int=1), created, seen)


def test_a_stored_identifier_is_restored_without_the_input_rules():
    # Stored before a rule tightened (here: contains a space); it must still load.
    restored = Identifier.restore("old name", "old name")
    assert restored.value == "old name"
    assert restored.normalised == "old name"


async def test_registering_with_invalid_input_when_an_account_exists_is_a_409(api: AsyncClient):
    first = await api.post(REGISTER, json={"identifier": "owner", "password": PASSWORD})
    assert first.status_code == 201

    again = await api.post(REGISTER, json={"identifier": "own er", "password": "short"})

    assert again.status_code == 409


async def test_a_401_carries_www_authenticate(api: AsyncClient):
    no_session = await api.get(SESSION)
    assert no_session.status_code == 401
    assert no_session.headers["www-authenticate"]

    await api.post(REGISTER, json={"identifier": "owner", "password": PASSWORD})
    wrong = await api.post(LOGIN, json={"identifier": "owner", "password": PASSWORD + "x"})
    assert wrong.status_code == 401
    assert wrong.headers["www-authenticate"]


async def test_save_writes_every_changeable_column(engine: AsyncEngine):
    factory = async_sessionmaker(engine, expire_on_commit=False)
    original = Account(UUID(int=1), Identifier("Owner@Example.com"), "hash-1", NOW)
    async with factory() as s, s.begin():
        await SqlAccountRepository(s).add(original)

    changed = Account(
        UUID(int=1), Identifier("Other@Example.com"), "hash-2", datetime(2026, 1, 1, tzinfo=UTC)
    )
    async with factory() as s, s.begin():
        await SqlAccountRepository(s).save(changed)

    async with AsyncSession(engine) as s:
        loaded = await SqlAccountRepository(s).get(UUID(int=1))
    assert loaded is not None
    assert loaded.identifier.value == "Other@Example.com"
    assert loaded.identifier.normalised == "other@example.com"
    assert loaded.password_hash == "hash-2"
    assert loaded.created_at == datetime(2026, 1, 1, tzinfo=UTC)
