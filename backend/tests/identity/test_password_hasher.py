"""Integration: the pwdlib Argon2id adapter round trip."""

import threading
from typing import Any

from app.identity.adapters.outbound.password_hasher import Argon2idPasswordHasher

PASSWORD = "correct-horse-" + "battery"


async def test_hash_verifies_and_rejects_a_wrong_password():
    hasher = Argon2idPasswordHasher()
    hashed = await hasher.hash(PASSWORD)

    assert hashed.startswith("$argon2id$")
    assert PASSWORD not in hashed
    assert await hasher.verify(PASSWORD, hashed)
    assert not await hasher.verify(PASSWORD + "x", hashed)


async def test_uses_the_owasp_parameters():
    hashed = await Argon2idPasswordHasher().hash(PASSWORD)
    assert "$m=19456,t=2,p=1$" in hashed


async def test_a_malformed_hash_does_not_verify():
    assert not await Argon2idPasswordHasher().verify(PASSWORD, "not-a-hash")


async def test_the_dummy_hash_is_a_real_argon2id_hash_that_rejects_passwords():
    hasher = Argon2idPasswordHasher()
    dummy = await hasher.dummy_hash()

    assert "$argon2id$" in dummy
    assert "$m=19456,t=2,p=1$" in dummy
    assert not await hasher.verify(PASSWORD, dummy)
    assert await hasher.dummy_hash() == dummy


async def test_hashing_and_verifying_run_off_the_event_loop():
    loop_thread = threading.get_ident()
    hasher = Argon2idPasswordHasher()
    threads: list[int] = []
    inner = hasher._hasher  # pyright: ignore[reportPrivateUsage]
    real_hash, real_verify = inner.hash, inner.verify

    def hash_(password: str, **kwargs: Any) -> str:
        threads.append(threading.get_ident())
        return real_hash(password, **kwargs)

    def verify(password: str, password_hash: str) -> bool:
        threads.append(threading.get_ident())
        return real_verify(password, password_hash)

    inner.hash, inner.verify = hash_, verify  # pyright: ignore[reportAttributeAccessIssue]
    hashed = await hasher.hash(PASSWORD)
    await hasher.verify(PASSWORD, hashed)

    assert len(threads) == 2
    assert loop_thread not in threads
