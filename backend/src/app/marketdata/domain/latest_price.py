"""The latest price of a Symbol: the newer of its stored quote and its last adjusted close."""

from dataclasses import dataclass
from datetime import UTC, datetime, time
from typing import Literal

from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.marketdata.domain.trading_calendar import AMSTERDAM
from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money

PriceSource = Literal["quote", "close"]

SESSION_CLOSE = time(17, 30)
"""The close of the Xetra, Euronext and Borsa Italiana sessions, Europe/Amsterdam time."""


@dataclass(frozen=True, slots=True)
class LatestReading:
    price: Money
    as_of: datetime
    source: PriceSource


def newest(quote: Quote | None, close: PriceBar | None, currency: Currency) -> LatestReading | None:
    """A close counts as of the market close (17:30 Amsterdam), so an earlier quote loses.

    A tie goes to the quote. `None` when there is neither.
    """
    close_reading = (
        None
        if close is None
        else LatestReading(
            Money(close.adjusted_close, currency),
            datetime.combine(close.day, SESSION_CLOSE, AMSTERDAM).astimezone(UTC),
            "close",
        )
    )
    if quote is None:
        return close_reading
    quote_reading = LatestReading(quote.price, quote.as_of, "quote")
    if close_reading is None or quote_reading.as_of >= close_reading.as_of:
        return quote_reading
    return close_reading
