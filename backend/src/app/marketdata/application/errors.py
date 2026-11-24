"""Application errors of the marketdata module."""


class SymbolNotFoundError(Exception):
    """No Symbol has the given ID."""


class SymbolAlreadyAddedError(Exception):
    """A Symbol with this ISIN, exchange and ticker is already added."""


class InvalidCursorError(Exception):
    """The page cursor was not produced by this API."""


class ProviderError(Exception):
    """The market data provider could not answer (unknown listing, bad response)."""


class ProviderUnavailableError(ProviderError):
    """The market data provider cannot be reached right now."""
