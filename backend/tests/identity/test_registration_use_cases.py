"""Seam 2: the registration use cases with in-memory fakes and a fixed Clock."""

from datetime import UTC, datetime

import pytest

from app.identity.application.commands.register_account import RegisterAccount
from app.identity.application.errors import RegistrationClosedError
from app.identity.application.queries.registration_status import GetRegistrationStatus
from app.identity.domain.account import (
    Identifier,
    InvalidIdentifierError,
    PasswordPolicy,
    PasswordPolicyError,
)
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from tests.identity.fakes import FakeHasher, InMemoryAccounts

NOW = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)
PASSWORD = "x" * 12


@pytest.fixture
def accounts() -> InMemoryAccounts:
    return InMemoryAccounts()


@pytest.fixture
def register(accounts: InMemoryAccounts) -> RegisterAccount:
    return RegisterAccount(accounts, FakeHasher(), FixedClock(NOW), SequentialIdGenerator())


async def test_registration_is_open_until_an_account_exists(
    accounts: InMemoryAccounts, register: RegisterAccount
):
    status = GetRegistrationStatus(accounts)
    assert (await status()).open is True

    await register("owner@example.com", PASSWORD)

    assert (await status()).open is False


async def test_registration_status_carries_the_minimum_password_length(
    accounts: InMemoryAccounts,
):
    assert (
        await GetRegistrationStatus(accounts)()
    ).password_min_length == PasswordPolicy.MIN_LENGTH


async def test_register_creates_the_account_with_a_hash_only(
    accounts: InMemoryAccounts, register: RegisterAccount
):
    await register("Owner@Example.com", PASSWORD)

    [account] = accounts.accounts
    assert account.identifier.value == "Owner@Example.com"
    assert account.identifier.normalised == "owner@example.com"
    assert account.password_hash != PASSWORD
    assert await FakeHasher().verify(PASSWORD, account.password_hash)
    assert account.created_at == NOW


async def test_a_second_account_is_refused(register: RegisterAccount):
    await register("owner", PASSWORD)
    with pytest.raises(RegistrationClosedError):
        await register("someone-else", PASSWORD)


async def test_a_second_registration_is_closed_even_with_invalid_input(register: RegisterAccount):
    await register("owner", PASSWORD)
    with pytest.raises(RegistrationClosedError):
        await register("own er", "short")


async def test_identifiers_differing_only_in_case_are_the_same_account(
    accounts: InMemoryAccounts, register: RegisterAccount
):
    await register("Owner@Example.com", PASSWORD)
    with pytest.raises(RegistrationClosedError):
        await register("owner@example.com", PASSWORD)
    assert Identifier("owner@example.com") == accounts.accounts[0].identifier


@pytest.mark.parametrize("length", [12, 1024])
async def test_password_length_within_policy_is_accepted(register: RegisterAccount, length: int):
    await register("owner", "p" * length)


@pytest.mark.parametrize("length", [11, 1025])
async def test_password_length_outside_policy_is_refused(
    accounts: InMemoryAccounts, register: RegisterAccount, length: int
):
    with pytest.raises(PasswordPolicyError):
        await register("owner", "p" * length)
    assert accounts.accounts == []


@pytest.mark.parametrize("raw", ["ab", "a" * 255, "own er", "own\ter", "   "])
async def test_invalid_identifiers_are_refused(
    accounts: InMemoryAccounts, register: RegisterAccount, raw: str
):
    with pytest.raises(InvalidIdentifierError):
        await register(raw, PASSWORD)
    assert accounts.accounts == []


@pytest.mark.parametrize("raw", ["abc", "a" * 254, "  owner  "])
async def test_valid_identifiers_are_accepted(register: RegisterAccount, raw: str):
    await register(raw, PASSWORD)
