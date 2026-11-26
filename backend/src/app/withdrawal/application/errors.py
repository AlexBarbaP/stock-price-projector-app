"""Application errors of the withdrawal module."""


class InvalidCursorError(ValueError):
    """A history cursor this API did not produce."""
