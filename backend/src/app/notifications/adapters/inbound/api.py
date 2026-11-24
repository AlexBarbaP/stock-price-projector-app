"""The notifications module's published interface, backed by its own database transactions."""

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.notifications.adapters.outbound.notifications import SqlNotificationRepository
from app.notifications.application.commands.report_unhandled_error import ReportUnhandledError
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock


class SqlNotificationsApi:
    """`NotificationsApi`: each call runs in a fresh transaction of its own."""

    def __init__(
        self, session_factory: async_sessionmaker[AsyncSession], clock: Clock, ids: IdGenerator
    ) -> None:
        self._session_factory = session_factory
        self._clock = clock
        self._ids = ids

    async def report_unhandled_error(
        self, fingerprint: str, source: str, reference_id: str
    ) -> None:
        async with self._session_factory() as session, session.begin():
            report = ReportUnhandledError(
                SqlNotificationRepository(session), self._clock, self._ids
            )
            await report(fingerprint, source, reference_id)
