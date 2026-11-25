"""Domain errors of the portfolio module."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from app.shared_kernel.errors import DomainError, InvalidValueError


class InvalidTransactionError(InvalidValueError):
    """A Transaction's fields break its type's rules, or it does not fit the ledger.

    `field` names the Transaction attribute at fault, when one applies.
    """

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


class UnknownTransactionError(DomainError):
    """The ledger holds no Transaction with this ID."""

    def __init__(self, transaction_id: UUID) -> None:
        super().__init__(f"No transaction {transaction_id} in this ledger.")
        self.transaction_id = transaction_id


class NegativeHoldingError(DomainError):
    """A sell would take the Symbol's shares below zero on `trade_date`."""

    def __init__(self, trade_date: date, held: Decimal, requested: Decimal) -> None:
        super().__init__(
            f"Selling {requested} shares on {trade_date.isoformat()} would leave a negative "
            f"holding: only {held} held then."
        )
        self.trade_date = trade_date
        self.held = held
        self.requested = requested


class ImportExpiredError(DomainError):
    """The Import's expiry has passed; it refuses every action."""

    def __init__(self, import_id: UUID) -> None:
        super().__init__(f"Import {import_id} has expired.")
        self.import_id = import_id
