"""Application errors of the portfolio module."""


class ConcurrentChangeError(Exception):
    """Another command changed the same ledger first; nothing was saved."""


class InvalidCursorError(Exception):
    """The page cursor was not produced by this API."""


class SymbolNotTrackedError(Exception):
    """The Symbol is not tracked in the market data module."""


class HoldingNotFoundError(Exception):
    """No Transaction references the Symbol, so it has no Holding."""


class DuplicateTransactionError(Exception):
    """A Transaction with the same source and external reference is already stored."""


class UnrecognisedFormatError(Exception):
    """No registered parser, or more than one, claims the uploaded file."""


class ImportNotFoundError(Exception):
    """No Import with this ID is stored."""
