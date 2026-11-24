"""Quote: a delayed price with the time it refers to and the time it was fetched."""

from dataclasses import dataclass
from datetime import datetime

from app.shared_kernel.money import Money


@dataclass(frozen=True, slots=True)
class Quote:
    price: Money
    as_of: datetime
    fetched_at: datetime
