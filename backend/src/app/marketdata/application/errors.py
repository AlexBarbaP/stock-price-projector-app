"""Application errors of the marketdata module."""

from datetime import datetime
from enum import StrEnum


class SymbolNotFoundError(Exception):
    """No Symbol has the given ID."""


class SymbolInUseError(Exception):
    """The Symbol has Transactions in the portfolio, so it cannot be removed."""


class SymbolAlreadyAddedError(Exception):
    """A Symbol with this ISIN, exchange and ticker is already added."""


class InvalidCursorError(Exception):
    """The page cursor was not produced by this API."""


class ProviderError(Exception):
    """The market data provider could not answer (unknown listing, bad response)."""


class ListingMismatchError(ProviderError):
    """The provider resolved a listing with another ISIN than the one requested."""


class UnavailableReason(StrEnum):
    """Why the adapter refused a call without making it."""

    CIRCUIT_OPEN = "circuit_open"
    BUDGET_EXHAUSTED = "budget_exhausted"


class ProviderUnavailableError(ProviderError):
    """The market data provider cannot be reached right now.

    `reason` is set when the adapter refused the call without making it (`until` says when it may
    be tried again). `announce` is true on exactly one such refusal per breaker opening (closed to
    open only: a failed half-open trial re-opens it silently) and per budget day; `Resilience`
    then publishes `ProviderUnavailable` through the `ProviderNotices` port (the use cases publish
    only `PriceUpdateFailed`; the `notifications` module subscribes to both).
    """

    def __init__(
        self,
        message: str = "The market data provider cannot be reached right now.",
        *,
        reason: UnavailableReason | None = None,
        until: datetime | None = None,
        announce: bool = False,
    ) -> None:
        super().__init__(message)
        self.reason = reason
        self.until = until
        self.announce = announce
