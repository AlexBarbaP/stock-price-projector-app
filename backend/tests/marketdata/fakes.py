"""Fakes of the marketdata outbound ports (use-case seam). No test reaches the network.

The ISINs are clearly fake (`ZZTEST...`) and pass the shared-kernel check digit.
"""

from datetime import date

from app.marketdata.application.errors import ProviderError
from app.marketdata.domain.listing import Listing
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.quote import Quote
from app.marketdata.domain.symbol import Symbol
from app.ports.events import DomainEvent
from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId

EUR = Currency("EUR")
USD = Currency("USD")
FAKE_ISIN = "ZZTEST000004"
OTHER_FAKE_ISIN = "ZZTEST000012"
USD_FAKE_ISIN = "ZZTEST000020"


def listing(
    isin: str = FAKE_ISIN,
    exchange: str = "XETR",
    ticker: str = "FAKE.DE",
    name: str = "Fake World Fund",
    currency: Currency = EUR,
) -> Listing:
    return Listing(ISIN(isin), exchange, ticker, name, currency)


class FakeMarketDataProvider:
    """Knows a fixed set of listings; `resolve` raises `ProviderError` for any other."""

    def __init__(self, *listings: Listing) -> None:
        self._listings = {(item.isin, item.exchange, item.ticker): item for item in listings}
        self.resolved: list[tuple[ISIN, str, str]] = []
        self.search_error: ProviderError | None = None

    async def search(self, query: str) -> list[Listing]:
        """Case-insensitive substring match on name, ticker or ISIN, like a real search box."""
        if self.search_error is not None:
            raise self.search_error
        needle = query.casefold()
        return [
            item
            for item in self._listings.values()
            if needle in item.name.casefold()
            or needle in item.ticker.casefold()
            or needle in item.isin.value.casefold()
        ]

    async def resolve(self, isin: ISIN, exchange: str, ticker: str) -> Listing:
        self.resolved.append((isin, exchange, ticker))
        try:
            return self._listings[(isin, exchange, ticker)]
        except KeyError:
            raise ProviderError("unknown listing") from None

    async def daily_history(self, ticker: str, from_day: date) -> list[PriceBar]:
        raise NotImplementedError

    async def quote(self, ticker: str) -> Quote:
        raise NotImplementedError


class InMemorySymbols:
    """Fake `SymbolRepository`. Like a database, it hands out what was stored."""

    def __init__(self) -> None:
        self.stored: dict[SymbolId, Symbol] = {}

    async def add(self, symbol: Symbol) -> None:
        self.stored[symbol.symbol_id] = symbol

    async def listing_exists(self, isin: ISIN, exchange: str, ticker: str) -> bool:
        return any(
            (s.isin, s.exchange, s.ticker) == (isin, exchange, ticker) for s in self.stored.values()
        )

    async def delete(self, symbol_id: SymbolId) -> bool:
        return self.stored.pop(symbol_id, None) is not None


class RecordingPublisher:
    """Fake `EventPublisher`."""

    def __init__(self) -> None:
        self.events: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        self.events.append(event)
