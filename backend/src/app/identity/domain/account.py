"""The Account aggregate, its identifier and the password policy (spec 01, Grill Decisions 1-2)."""

from dataclasses import dataclass, field, replace
from datetime import datetime
from uuid import UUID

from app.shared_kernel.errors import DomainError, InvalidValueError

IDENTIFIER_MIN_LENGTH = 3
IDENTIFIER_MAX_LENGTH = 254


class InvalidIdentifierError(InvalidValueError):
    """The e-mail or username breaks the identifier rules."""


class PasswordPolicyError(DomainError):
    """The password breaks the password policy."""


@dataclass(frozen=True)
class Identifier:
    """E-mail or username: kept as entered (trimmed), compared case-insensitively.

    Equality and hashing use only the normalised form, so `Owner@Example.com` and
    `owner@example.com` are the same identifier.
    """

    value: str = field(compare=False)
    normalised: str = field(init=False)

    def __post_init__(self) -> None:
        trimmed = self.value.strip()
        if not IDENTIFIER_MIN_LENGTH <= len(trimmed) <= IDENTIFIER_MAX_LENGTH:
            raise InvalidIdentifierError(
                f"E-mail or username must be {IDENTIFIER_MIN_LENGTH} to "
                f"{IDENTIFIER_MAX_LENGTH} characters."
            )
        if any(c.isspace() for c in trimmed):
            raise InvalidIdentifierError("E-mail or username must not contain spaces.")
        object.__setattr__(self, "value", trimmed)
        object.__setattr__(self, "normalised", trimmed.casefold())

    @classmethod
    def restore(cls, value: str, normalised: str) -> Identifier:
        """Rebuild a stored identifier as it was saved, without the input rules of creation."""
        restored = object.__new__(cls)
        object.__setattr__(restored, "value", value)
        object.__setattr__(restored, "normalised", normalised)
        return restored


class PasswordPolicy:
    """Length only, no composition rules (NIST). The maximum bounds Argon2id work."""

    MIN_LENGTH = 12
    MAX_LENGTH = 1024

    @classmethod
    def check(cls, password: str) -> None:
        if len(password) < cls.MIN_LENGTH:
            raise PasswordPolicyError(f"Password must be at least {cls.MIN_LENGTH} characters.")
        if len(password) > cls.MAX_LENGTH:
            raise PasswordPolicyError(f"Password must be at most {cls.MAX_LENGTH:,} characters.")


@dataclass(frozen=True)
class Account:
    """The single account. Holds only the password hash, never the password."""

    id: UUID
    identifier: Identifier
    password_hash: str
    created_at: datetime

    def __post_init__(self) -> None:
        if not self.password_hash:
            raise InvalidValueError("An account needs a password hash.")
        if self.created_at.utcoffset() is None:
            raise InvalidValueError("created_at must be timezone-aware.")

    def change_password(self, new_hash: str) -> Account:
        """The account with its password hash replaced (the aggregate is immutable)."""
        return replace(self, password_hash=new_hash)
