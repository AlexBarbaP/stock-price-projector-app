"""Domain errors raised by the shared kernel."""


class DomainError(Exception):
    """Base class for domain rule violations."""


class InvalidValueError(DomainError, ValueError):
    """A value object was constructed with an invalid value."""


class CurrencyMismatchError(DomainError):
    """Two Money values of different currencies were combined or compared."""
