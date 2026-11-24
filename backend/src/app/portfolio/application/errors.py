"""Application errors of the portfolio module."""


class ConcurrentChangeError(Exception):
    """Another command changed the same ledger first; nothing was saved."""


class SymbolNotTrackedError(Exception):
    """The Symbol is not tracked in the market data module."""
