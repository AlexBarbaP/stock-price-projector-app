"""Result types of the marketdata queries."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from app.marketdata.application.api import LatestPrice
from app.marketdata.domain.latest_price import PriceSource
from app.marketdata.domain.symbol import BackfillState


class LatestPriceView(BaseModel, frozen=True):
    """The newer of the stored quote and the last adjusted close, with its age."""

    price: Decimal
    """Euro, four decimal places."""
    as_of: datetime
    source: PriceSource
    data_age_seconds: int


class SymbolView(BaseModel, frozen=True):
    id: UUID
    isin: str
    exchange: str
    exchange_name: str
    ticker: str
    name: str
    currency: str
    first_trading_date: date | None
    """A provider hint while the Backfill is pending or running; history is ready only once
    `backfill_state` is `complete`."""
    backfill_state: BackfillState
    backfill_finished_at: datetime | None
    latest_price: LatestPriceView | None = None
    """`None` while the Symbol has no stored price."""


class QuoteRefreshView(BaseModel, frozen=True):
    """The outcome of a quote refresh: the latest price and whether it is a stored fallback."""

    symbol_id: UUID
    latest_price: LatestPriceView | None
    stale: bool
    """True when the provider could not answer; the price is then the stored one."""


class ListingView(BaseModel, frozen=True):
    """A provider search result with whether it can be added; `symbol_id` when already tracked."""

    isin: str
    exchange: str
    exchange_name: str
    ticker: str
    name: str
    currency: str
    can_add: bool
    reason: str | None
    symbol_id: UUID | None


class PriceSeriesView(BaseModel, frozen=True):
    """Two parallel arrays, sorted by date. Closes are adjusted closes (four decimal places)."""

    dates: list[date]
    closes: list[Decimal]


def latest_price_view(latest: LatestPrice | None) -> LatestPriceView | None:
    if latest is None:
        return None
    return LatestPriceView(
        price=latest.price.amount,
        as_of=latest.as_of,
        source=latest.source,
        data_age_seconds=int(latest.data_age.total_seconds()),
    )
