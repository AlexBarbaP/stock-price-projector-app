"""In-memory fake of the notifications outbound port (seam 2).

Like a database, it hands out copies: a change reaches the store only through `save`.
"""

from collections.abc import Mapping, Sequence
from datetime import datetime
from uuid import UUID

from app.marketdata.application.api import (
    LatestPrice,
    ListingSummary,
    MarketdataApi,
    PriceHistoryStamp,
    PriceSeries,
    SymbolSummary,
)
from app.notifications.domain.notification import Notification
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId


def _copy(n: Notification) -> Notification:
    return Notification(
        n.id,
        n.kind,
        n.severity,
        n.title,
        n.message,
        n.link,
        n.created_at,
        n.read_at,
        n.source_event_id,
        n.fingerprint,
        n.occurrences,
        n.dedup_key,
        n.reference,
    )


class InMemoryNotifications:
    """Fake `NotificationRepository`."""

    def __init__(self) -> None:
        self._stored: dict[UUID, Notification] = {}

    @property
    def notifications(self) -> list[Notification]:
        """Copies of what is stored, oldest first."""
        return [_copy(n) for n in self._stored.values()]

    async def add(self, notification: Notification) -> None:
        self._stored[notification.id] = _copy(notification)

    async def add_new(self, notifications: Sequence[Notification]) -> int:
        added = 0
        for n in notifications:
            stored = self._stored.values()
            if (
                n.source_event_id is not None
                and await self.exists_for_source_event(n.source_event_id)
            ) or (n.dedup_key is not None and any(s.dedup_key == n.dedup_key for s in stored)):
                continue
            await self.add(n)
            added += 1
        return added

    async def exists_for_source_event(self, source_event_id: UUID) -> bool:
        return any(n.source_event_id == source_event_id for n in self._stored.values())

    async def newest_for_fingerprint(self, fingerprint: str) -> Notification | None:
        matching = [n for n in self._stored.values() if n.fingerprint == fingerprint]
        newest = max(matching, key=lambda n: (n.created_at, n.id), default=None)
        return None if newest is None else _copy(newest)

    async def get(self, notification_id: UUID) -> Notification | None:
        found = self._stored.get(notification_id)
        return None if found is None else _copy(found)

    async def save(self, notification: Notification) -> None:
        if notification.id not in self._stored:
            raise LookupError("Notification does not exist.")
        self._stored[notification.id] = _copy(notification)

    async def mark_all_read(self, now: datetime) -> int:
        unread = [n for n in self._stored.values() if n.read_at is None]
        for n in unread:
            n.mark_read(now)
        return len(unread)


class NoSymbolsMarketdata(MarketdataApi):
    """A `MarketdataApi` that knows no Symbols; the other calls are never made in these tests."""

    async def symbol_summaries(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSummary]:
        return {}

    async def find_symbols_by_isins(
        self, isins: Sequence[ISIN]
    ) -> Mapping[ISIN, Sequence[SymbolSummary]]:
        raise NotImplementedError

    async def added_symbol_ids(self) -> Sequence[SymbolId]:
        raise NotImplementedError

    async def adjusted_close_series(self, symbol_id: SymbolId, period: DateRange) -> PriceSeries:
        raise NotImplementedError

    async def adjusted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        raise NotImplementedError

    async def price_history_stamps(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, PriceHistoryStamp]:
        raise NotImplementedError

    async def quoted_close_series(self, symbol_id: SymbolId, period: DateRange) -> PriceSeries:
        raise NotImplementedError

    async def quoted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        raise NotImplementedError

    async def latest_prices(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, LatestPrice]:
        raise NotImplementedError

    async def listings_of_isin(self, isin: ISIN) -> Sequence[ListingSummary]:
        raise NotImplementedError
