"""Result types of the marketdata queries."""

from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel

from app.marketdata.domain.symbol import BackfillState


class SymbolView(BaseModel, frozen=True):
    id: UUID
    isin: str
    exchange: str
    ticker: str
    name: str
    currency: str
    first_trading_date: date | None
    backfill_state: BackfillState
    backfill_finished_at: datetime | None


class ListingView(BaseModel, frozen=True):
    """A provider search result with whether it can be added; `symbol_id` when already tracked."""

    isin: str
    exchange: str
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
