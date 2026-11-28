"""Listing: a provider search result, one security on one exchange."""

from dataclasses import dataclass
from datetime import date
from typing import NamedTuple

from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN


class ListingKey(NamedTuple):
    """What identifies a listing: one security on one exchange under one ticker."""

    isin: ISIN
    exchange: str
    ticker: str


@dataclass(frozen=True, slots=True)
class Listing:
    isin: ISIN
    exchange: str
    ticker: str
    name: str
    currency: Currency
    first_trading_date: date | None = None
    """The provider's hint of the first trading day, when it gives one."""

    @property
    def key(self) -> ListingKey:
        return ListingKey(self.isin, self.exchange, self.ticker)
