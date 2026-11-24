"""Domain errors of the marketdata module."""

from app.shared_kernel.errors import InvalidValueError

ONLY_EUR_REASON = "Only EUR listings can be added"


class NonEurListingError(InvalidValueError):
    """The listing trades in a currency other than EUR."""

    def __init__(self) -> None:
        super().__init__(ONLY_EUR_REASON)
