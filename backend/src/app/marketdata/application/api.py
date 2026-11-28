"""Published application interface of the marketdata module, and its events.

Other modules may import only this file.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from enum import StrEnum
from typing import ClassVar, Protocol
from uuid import UUID

from pydantic import AwareDatetime

from app.marketdata.application.errors import UnavailableReason as UnavailableReason
from app.marketdata.domain.latest_price import PriceSource
from app.marketdata.domain.symbol import BackfillState
from app.marketdata.domain.venue import venue_name as venue_name
from app.ports.events import DomainEvent
from app.shared_kernel.currency import Currency
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId


@dataclass(frozen=True, slots=True)
class SymbolSummary:
    symbol_id: SymbolId
    isin: ISIN
    exchange: str
    ticker: str
    name: str
    currency: Currency
    backfill_state: BackfillState


@dataclass(frozen=True, slots=True)
class ListingSummary:
    """A Listing as the provider reports it; not necessarily added as a Symbol."""

    isin: ISIN
    exchange: str
    ticker: str
    name: str
    currency: Currency


class ListingsUnavailableError(Exception):
    """The market data provider could not answer right now (unavailable or a bad response)."""


@dataclass(frozen=True, slots=True)
class LatestPrice:
    symbol_id: SymbolId
    price: Money
    as_of: datetime
    source: PriceSource
    """`quote` or `close`: whichever is newer."""
    data_age: timedelta
    """The Clock's now minus `as_of`, never negative."""


class SymbolAdded(DomainEvent):
    """A Symbol was added. Payload: IDs and listing codes only."""

    event_type: ClassVar[str] = "marketdata.SymbolAdded"
    symbol_id: UUID
    isin: str
    exchange: str
    ticker: str


class SymbolRemoved(DomainEvent):
    event_type: ClassVar[str] = "marketdata.SymbolRemoved"
    symbol_id: UUID


@dataclass(frozen=True, slots=True)
class PricePoint:
    day: date
    close: Decimal
    """The series' kind of close (Adjusted or Quoted), four decimal places (ADR 0004)."""


@dataclass(frozen=True, slots=True)
class PriceSeries:
    symbol_id: SymbolId
    currency: Currency
    points: Sequence[PricePoint]
    """Sorted by day, one point per day."""


@dataclass(frozen=True, slots=True)
class PriceHistoryStamp:
    """What is stored of a Symbol's adjusted closes, without the closes: first day, last day and
    row count. A backfill or a re-adjustment that adds or drops days changes it; use it to key
    a cache on the history without reading it."""

    symbol_id: SymbolId
    first_day: date
    last_day: date
    count: int


class PricesUpdated(DomainEvent):
    """A Symbol's stored prices are current up to `last_price_date`.

    A completed backfill publishes it with no `trading_day`; the daily job sets it.
    """

    event_type: ClassVar[str] = "marketdata.PricesUpdated"
    symbol_id: UUID
    trading_day: date | None = None
    last_price_date: date


class FailureReason(StrEnum):
    """Why a price update failed; the code travels in `PriceUpdateFailed.reason`."""

    PROVIDER_UNAVAILABLE = "provider_unavailable"
    PROVIDER_ERROR = "provider_error"
    NO_HISTORY = "no_history"
    # The adapter refused the call without making it: the budget is spent or the breaker is open.
    BUDGET_EXHAUSTED = "budget_exhausted"
    CIRCUIT_OPEN = "circuit_open"


class PriceUpdateFailed(DomainEvent):
    """Prices could not be updated. `scope` is `job_run` or `backfill`; `reason` is a code."""

    event_type: ClassVar[str] = "marketdata.PriceUpdateFailed"
    scope: str
    symbol_ids: list[UUID]
    reason: FailureReason
    data_as_of: date | None


class ProviderUnavailable(DomainEvent):
    """The provider is refusing calls: its circuit breaker opened or the daily budget ran out.

    `reason` is `circuit_open` or `budget_exhausted`; `until` is when calls may resume.
    Published once per breaker opening and once per budget day.
    """

    event_type: ClassVar[str] = "marketdata.ProviderUnavailable"
    reason: UnavailableReason
    until: AwareDatetime | None


class DailyPricesUpdated(DomainEvent):
    """One trading day's prices were stored for `symbol_ids`.

    `is_latest` is true only for the newest trading day of a catch-up.
    """

    event_type: ClassVar[str] = "marketdata.DailyPricesUpdated"
    trading_day: date
    symbol_ids: list[UUID]
    is_latest: bool
    job_run_id: UUID


class MarketdataApi(Protocol):
    async def symbol_summaries(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSummary]:
        """One query; unknown IDs are absent."""
        ...

    async def find_symbols_by_isins(
        self, isins: Sequence[ISIN]
    ) -> Mapping[ISIN, Sequence[SymbolSummary]]:
        """One query (an IN-list over the ISINs); an ISIN with no tracked Symbol is absent."""
        ...

    async def added_symbol_ids(self) -> Sequence[SymbolId]:
        """Every added Symbol's ID, one query."""
        ...

    async def adjusted_close_series(self, symbol_id: SymbolId, period: DateRange) -> PriceSeries:
        """One query; sorted by day; empty when nothing is stored for the period."""
        ...

    async def adjusted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        """One query for every Symbol; a Symbol with no rows maps to an empty series."""
        ...

    async def quoted_close_series(self, symbol_id: SymbolId, period: DateRange) -> PriceSeries:
        """Quoted closes: one query; sorted by day; a day without a Quoted close is left out."""
        ...

    async def quoted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        """Quoted closes, one query for every Symbol; a day without a Quoted close is left out,
        and a Symbol with none maps to an empty series."""
        ...

    async def price_history_stamps(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, PriceHistoryStamp]:
        """One aggregate query for the batch; a Symbol with no stored closes is absent."""
        ...

    async def latest_prices(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, LatestPrice]:
        """One query for the batch; a Symbol with no price is absent."""
        ...

    async def listings_of_isin(self, isin: ISIN) -> Sequence[ListingSummary]:
        """The provider's listings of the ISIN, in any currency (one provider search by ISIN,
        which also finds the fund's other listings, ADR 0042). Calls the provider: use on demand
        only. Raises `ListingsUnavailableError` when the provider cannot answer."""
        ...
