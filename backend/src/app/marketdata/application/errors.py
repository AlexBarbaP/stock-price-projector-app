"""Application errors of the marketdata module."""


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


class ProviderUnavailableError(ProviderError):
    """The market data provider cannot be reached right now."""
