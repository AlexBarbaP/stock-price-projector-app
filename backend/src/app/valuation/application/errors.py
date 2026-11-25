"""Application errors of the valuation module."""


class SymbolNotFoundError(Exception):
    """No Symbol has the given ID."""


class NoPricesError(Exception):
    """The Symbol has no stored prices, so nothing can be projected."""
