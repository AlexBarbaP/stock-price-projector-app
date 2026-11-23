"""Integration: the pwdlib Argon2id adapter round trip."""

from app.identity.adapters.outbound.password_hasher import Argon2idPasswordHasher

PASSWORD = "correct-horse-" + "battery"


def test_hash_verifies_and_rejects_a_wrong_password():
    hasher = Argon2idPasswordHasher()
    hashed = hasher.hash(PASSWORD)

    assert hashed.startswith("$argon2id$")
    assert PASSWORD not in hashed
    assert hasher.verify(PASSWORD, hashed)
    assert not hasher.verify(PASSWORD + "x", hashed)


def test_uses_the_owasp_parameters():
    hashed = Argon2idPasswordHasher().hash(PASSWORD)
    assert "$m=19456,t=2,p=1$" in hashed


def test_a_malformed_hash_does_not_verify():
    assert not Argon2idPasswordHasher().verify(PASSWORD, "not-a-hash")


def test_the_dummy_hash_is_a_real_argon2id_hash_that_rejects_passwords():
    hasher = Argon2idPasswordHasher()
    dummy = hasher.dummy_hash()

    assert "$argon2id$" in dummy
    assert "$m=19456,t=2,p=1$" in dummy
    assert not hasher.verify(PASSWORD, dummy)
    assert hasher.dummy_hash() == dummy
