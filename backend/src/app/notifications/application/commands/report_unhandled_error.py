"""Command: report an unhandled error as a notification, throttled per fingerprint."""

from datetime import timedelta

from app.notifications.application.ports.outbound.notifications import NotificationRepository
from app.notifications.domain.notification import Notification, NotificationKind, Severity
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.shared_kernel.errors import InvalidValueError

THROTTLE_WINDOW = timedelta(hours=1)
TITLE = "Unexpected error"
MAX_SOURCE_LENGTH = 200


class ReportUnhandledError:
    def __init__(self, notifications: NotificationRepository, clock: Clock, ids: IdGenerator):
        self._notifications = notifications
        self._clock = clock
        self._ids = ids

    async def __call__(self, fingerprint: str, source: str, reference_id: str) -> None:
        """A repeat within an hour of the newest notification for `fingerprint` is counted on it."""
        if not reference_id.strip():
            raise InvalidValueError("An error report needs a reference ID from its caller.")
        # Read the newest first: it takes the fingerprint lock, so the clock is read under it and
        # a concurrent report that committed earlier cannot be newer than `now`.
        newest = await self._notifications.newest_for_fingerprint(fingerprint)
        now = self._clock.now()
        if newest is not None:
            # A wall clock that stepped back must not make the occurrence precede the notification.
            now = max(now, newest.created_at)
        if newest is not None and now - newest.created_at < THROTTLE_WINDOW:
            newest.record_occurrence(now)
            await self._notifications.save(newest)
            return
        await self._notifications.add(
            Notification.raised(
                id=self._ids.new_id(),
                kind=NotificationKind.UNEXPECTED_ERROR,
                severity=Severity.ERROR,
                title=TITLE,
                message=(
                    f"Something went wrong in {source[:MAX_SOURCE_LENGTH]}. "
                    f"Reference {reference_id}."
                ),
                created_at=now,
                fingerprint=fingerprint,
                reference=reference_id,
            )
        )
