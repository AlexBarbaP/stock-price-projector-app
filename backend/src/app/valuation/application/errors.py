"""Application errors of the valuation module."""


class SymbolNotFoundError(Exception):
    """No Symbol has the given ID."""


class NoPricesError(Exception):
    """The Symbol has no stored prices, so nothing can be projected."""


class InvalidPeriodError(Exception):
    """The analysis period ends after the last price date or holds no closes."""


class InvalidCursorError(Exception):
    """The page cursor was not produced by this API."""


class StaleSettingsError(Exception):
    """The settings changed since the caller read them (a newer version is stored)."""
