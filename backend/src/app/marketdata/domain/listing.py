"""Listing: a provider search result, one security on one exchange."""

from dataclasses import dataclass

from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN


@dataclass(frozen=True, slots=True)
class Listing:
    isin: ISIN
    exchange: str
    ticker: str
    name: str
    currency: Currency
