"""The in-memory fake behaves like a store: only `save` persists a change (seam 2)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.notifications.application.commands.mark_read import MarkRead
from app.notifications.domain.notification import Notification, NotificationKind, Severity
from app.platform.clock import FixedClock
from tests.notifications.fakes import InMemoryNotifications

AT = datetime(2026, 11, 24, 10, 0, tzinfo=UTC)
ID = UUID(int=1)


def _raised() -> Notification:
    return Notification.raised(
        ID, NotificationKind.UNEXPECTED_ERROR, Severity.ERROR, "t", "m", AT, fingerprint="fp"
    )


async def test_a_change_to_a_loaded_notification_is_lost_unless_saved():
    store = InMemoryNotifications()
    await store.add(_raised())

    loaded = await store.get(ID)
    assert loaded is not None
    loaded.mark_read(AT + timedelta(minutes=1))

    stored = await store.get(ID)
    assert stored is not None and stored.read_at is None


async def test_save_replaces_the_stored_notification():
    store = InMemoryNotifications()
    await store.add(_raised())
    loaded = await store.newest_for_fingerprint("fp")
    assert loaded is not None
    loaded.record_occurrence(AT + timedelta(minutes=1))

    await store.save(loaded)

    stored = await store.get(ID)
    assert stored is not None and stored.occurrences == 2


async def test_mark_read_persists_through_save():
    store = InMemoryNotifications()
    await store.add(_raised())

    await MarkRead(store, FixedClock(AT + timedelta(minutes=3)))(ID)

    stored = await store.get(ID)
    assert stored is not None and stored.read_at == AT + timedelta(minutes=3)
