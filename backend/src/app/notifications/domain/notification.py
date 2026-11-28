"""The Notification aggregate (spec 02, Grill Decision 13).

A notification is an in-app message. Nothing in this module sends anything outside the app, and
titles and messages are never logged.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID

from app.shared_kernel.errors import InvalidValueError

MAX_TITLE_LENGTH = 200
MAX_MESSAGE_LENGTH = 1000
MAX_DEDUP_KEY_LENGTH = 200


class NotificationKind(StrEnum):
    """Closed set; a spec that raises a new kind adds it here."""

    EVENT_DEAD_LETTERED = "event_dead_lettered"
    UNEXPECTED_ERROR = "unexpected_error"
    PRICE_UPDATE_FAILED = "price_update_failed"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    VALUATION_LABEL_CHANGED = "valuation_label_changed"
    PLAN_MONTH_STARTED = "plan_month_started"
    LIMIT_PRICE_REACHED = "limit_price_reached"


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"


class LinkScreen(StrEnum):
    """Screens a notification can point to; the frontend maps each to a route."""

    SYMBOL = "symbol"
    SYMBOLS = "symbols"
    WITHDRAWAL_PLAN = "withdrawal_plan"
    WALLET = "wallet"
    IMPORT = "import"
    SETTINGS = "settings"
    MARKET_DATA_SETTINGS = "market_data_settings"


@dataclass(frozen=True)
class NotificationLink:
    screen: LinkScreen
    id: str | None = None


def _aware(name: str, value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise InvalidValueError(f"{name} must be timezone-aware.")
    return value


def _bounded(name: str, value: str, limit: int) -> str:
    if not value.strip():
        raise InvalidValueError(f"A notification {name} must not be empty.")
    if len(value) > limit:
        raise InvalidValueError(f"A notification {name} is at most {limit} characters.")
    return value


class Notification:
    def __init__(
        self,
        id: UUID,
        kind: NotificationKind,
        severity: Severity,
        title: str,
        message: str,
        link: NotificationLink | None,
        created_at: datetime,
        read_at: datetime | None,
        source_event_id: UUID | None,
        fingerprint: str | None,
        occurrences: int,
        dedup_key: str | None = None,
        reference: str | None = None,
    ) -> None:
        if occurrences < 1:
            raise InvalidValueError("A notification has at least one occurrence.")
        self._id = id
        self._kind = kind
        self._severity = severity
        self._title = _bounded("title", title, MAX_TITLE_LENGTH)
        self._message = _bounded("message", message, MAX_MESSAGE_LENGTH)
        self._link = link
        self._created_at = _aware("created_at", created_at)
        self._read_at = None if read_at is None else _aware("read_at", read_at)
        self._source_event_id = source_event_id
        self._fingerprint = fingerprint
        self._occurrences = occurrences
        self._reference = reference
        self._dedup_key = (
            None if dedup_key is None else _bounded("dedup key", dedup_key, MAX_DEDUP_KEY_LENGTH)
        )

    @classmethod
    def raised(
        cls,
        id: UUID,
        kind: NotificationKind,
        severity: Severity,
        title: str,
        message: str,
        created_at: datetime,
        link: NotificationLink | None = None,
        source_event_id: UUID | None = None,
        fingerprint: str | None = None,
        dedup_key: str | None = None,
        reference: str | None = None,
    ) -> Notification:
        """A new, unread notification with one occurrence. `dedup_key` names the fact it reports
        (for example `label:<symbol>:<price date>`): at most one notification has it."""
        return cls(
            id,
            kind,
            severity,
            title,
            message,
            link,
            created_at,
            read_at=None,
            source_event_id=source_event_id,
            fingerprint=fingerprint,
            occurrences=1,
            dedup_key=dedup_key,
            reference=reference,
        )

    @property
    def id(self) -> UUID:
        return self._id

    @property
    def kind(self) -> NotificationKind:
        return self._kind

    @property
    def severity(self) -> Severity:
        return self._severity

    @property
    def title(self) -> str:
        return self._title

    @property
    def message(self) -> str:
        return self._message

    @property
    def link(self) -> NotificationLink | None:
        return self._link

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def read_at(self) -> datetime | None:
        return self._read_at

    @property
    def source_event_id(self) -> UUID | None:
        return self._source_event_id

    @property
    def fingerprint(self) -> str | None:
        return self._fingerprint

    @property
    def dedup_key(self) -> str | None:
        return self._dedup_key

    @property
    def reference(self) -> str | None:
        """The error reference to quote when reporting a problem, or None."""
        return self._reference

    @property
    def occurrences(self) -> int:
        return self._occurrences

    def mark_read(self, now: datetime) -> None:
        """Idempotent: the first read time stays; a read notification is never unread again."""
        if self._read_at is None:
            self._read_at = _aware("now", now)

    def record_occurrence(self, now: datetime) -> None:
        """The same problem happened again: count it instead of raising another notification."""
        if _aware("now", now) < self._created_at:
            raise InvalidValueError("An occurrence cannot be before the notification.")
        self._occurrences += 1
