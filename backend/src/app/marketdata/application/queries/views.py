"""Result types of the marketdata queries."""

from datetime import date, datetime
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
