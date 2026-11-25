"""Listing: a provider search result, one security on one exchange."""

from dataclasses import dataclass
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

    @property
    def key(self) -> ListingKey:
        return ListingKey(self.isin, self.exchange, self.ticker)
