"""RaiseNotification against an in-memory repository (seam 2)."""

from datetime import UTC, datetime
from uuid import UUID

from app.notifications.application.commands.raise_notification import (
    NotificationRequest,
    RaiseNotification,
)
from app.notifications.domain.notification import (
    LinkScreen,
    NotificationKind,
    NotificationLink,
    Severity,
)
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from tests.notifications.fakes import InMemoryNotifications

AT = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)
SOURCE = UUID(int=900)


def _raise_notification(repo: InMemoryNotifications) -> RaiseNotification:
    return RaiseNotification(repo, FixedClock(AT), SequentialIdGenerator())


async def test_it_raises_an_unread_notification():
    repo = InMemoryNotifications()

    await _raise_notification(repo)(
        NotificationRequest(
            NotificationKind.EVENT_DEAD_LETTERED,
            Severity.ERROR,
            "Background task failed after retries",
            "It failed.",
            link=NotificationLink(LinkScreen.SETTINGS),
            source_event_id=SOURCE,
        )
    )

    [n] = repo.notifications
    assert (n.id, n.kind, n.severity) == (UUID(int=1), "event_dead_lettered", "error")
    assert (n.title, n.message) == ("Background task failed after retries", "It failed.")
    assert n.link == NotificationLink(LinkScreen.SETTINGS)
    assert (n.created_at, n.read_at, n.occurrences, n.source_event_id) == (AT, None, 1, SOURCE)


async def test_raising_twice_with_the_same_source_event_creates_one_notification():
    repo = InMemoryNotifications()
    raise_ = _raise_notification(repo)

    for _ in range(2):
        await raise_(
            NotificationRequest(
                NotificationKind.EVENT_DEAD_LETTERED,
                Severity.ERROR,
                "Title",
                "Message",
                source_event_id=SOURCE,
            )
        )

    assert len(repo.notifications) == 1


async def test_different_source_events_each_raise_one():
    repo = InMemoryNotifications()
    raise_ = _raise_notification(repo)

    for n in (1, 2):
        await raise_(
            NotificationRequest(
                NotificationKind.EVENT_DEAD_LETTERED,
                Severity.ERROR,
                "Title",
                "Message",
                source_event_id=UUID(int=n),
            )
        )

    assert len(repo.notifications) == 2


async def test_without_a_source_event_every_call_raises():
    repo = InMemoryNotifications()
    raise_ = _raise_notification(repo)

    for _ in range(2):
        await raise_(
            NotificationRequest(NotificationKind.UNEXPECTED_ERROR, Severity.ERROR, "T", "M")
        )

    assert len(repo.notifications) == 2


async def test_raising_with_a_dedup_key_that_exists_is_a_no_op():
    repo = InMemoryNotifications()
    raise_ = _raise_notification(repo)

    for n in (1, 2):
        await raise_(
            NotificationRequest(
                NotificationKind.VALUATION_LABEL_CHANGED,
                Severity.INFO,
                "Valuation label changed",
                f"Fake World Fund: on price → overpriced (score +{n}).",
                source_event_id=UUID(int=n),
                dedup_key="label:fund:2026-11-25",
            )
        )

    [n] = repo.notifications
    assert n.dedup_key == "label:fund:2026-11-25"
    assert n.message == "Fake World Fund: on price → overpriced (score +1)."


async def test_raising_many_skips_existing_keys_and_raises_the_rest():
    repo = InMemoryNotifications()
    raise_ = _raise_notification(repo)
    await raise_(
        NotificationRequest(
            NotificationKind.VALUATION_LABEL_CHANGED, Severity.INFO, "T", "old", dedup_key="a"
        )
    )

    await raise_.raise_all(
        [
            NotificationRequest(
                NotificationKind.VALUATION_LABEL_CHANGED, Severity.INFO, "T", m, dedup_key=k
            )
            for m, k in (("again", "a"), ("new", "b"))
        ]
    )

    assert sorted(n.message for n in repo.notifications) == ["new", "old"]
