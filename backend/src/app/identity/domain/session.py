"""The Session aggregate and its idle-expiry rule (spec 01, Grill Decisions 3, 7 and 11)."""

from datetime import datetime, timedelta
from uuid import UUID

from app.shared_kernel.errors import InvalidValueError

IDLE_TIMEOUT = timedelta(minutes=30)


def _aware(name: str, value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise InvalidValueError(f"{name} must be timezone-aware.")
    return value


class Session:
    """A logged-in session of the account, known only by the hash of its token.

    The token itself never reaches the domain: the cookie holds it, the row holds its hash.
    """

    def __init__(
        self,
        token_hash: str,
        account_id: UUID,
        created_at: datetime,
        last_seen_at: datetime,
    ) -> None:
        if not token_hash:
            raise InvalidValueError("A session needs a token hash.")
        _aware("created_at", created_at)
        _aware("last_seen_at", last_seen_at)
        if last_seen_at < created_at:
            raise InvalidValueError("last_seen_at must not be before created_at.")
        self._token_hash = token_hash
        self._account_id = account_id
        self._created_at = created_at
        self._last_seen_at = last_seen_at

    @classmethod
    def start(cls, token_hash: str, account_id: UUID, now: datetime) -> Session:
        return cls(token_hash, account_id, created_at=now, last_seen_at=now)

    @property
    def token_hash(self) -> str:
        return self._token_hash

    @property
    def account_id(self) -> UUID:
        return self._account_id

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def last_seen_at(self) -> datetime:
        return self._last_seen_at

    def is_expired(self, now: datetime, idle_timeout: timedelta = IDLE_TIMEOUT) -> bool:
        """Expired when it has been idle for longer than the timeout."""
        return now - self._last_seen_at > idle_timeout

    def touch(self, now: datetime) -> None:
        """Record activity: the idle time starts again from `now`."""
        self._last_seen_at = max(self._last_seen_at, _aware("now", now))
