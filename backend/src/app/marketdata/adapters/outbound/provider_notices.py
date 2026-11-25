"""`ProviderNotices` on the outbox: `ProviderUnavailable` in its own short transaction."""

from collections.abc import Callable
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.marketdata.application.api import ProviderUnavailable
from app.marketdata.application.errors import UnavailableReason
from app.platform.events.outbox import OutboxEventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock


class OutboxProviderNotices:
    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        clock: Clock,
        ids: IdGenerator,
        on_commit: Callable[[], None],
    ) -> None:
        self._session_factory = session_factory
        self._clock = clock
        self._ids = ids
        self._on_commit = on_commit

    async def unavailable(self, reason: UnavailableReason, until: datetime | None) -> None:
        event = ProviderUnavailable(
            event_id=self._ids.new_id(),
            occurred_at=self._clock.now(),
            reason=reason.value,
            until=until,
        )
        async with self._session_factory() as session, session.begin():
            await OutboxEventPublisher(session, "marketdata", self._on_commit).publish(event)
