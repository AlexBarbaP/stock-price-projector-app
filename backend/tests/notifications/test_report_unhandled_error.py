"""ReportUnhandledError (spec 02, ticket 04): throttled per fingerprint, seam 2 with fakes."""

from datetime import UTC, datetime, timedelta

from app.notifications.application.commands.report_unhandled_error import ReportUnhandledError
from app.notifications.domain.notification import NotificationKind, Severity
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator
from tests.notifications.fakes import InMemoryNotifications

AT = datetime(2026, 11, 24, 10, 0, tzinfo=UTC)


def _use_case(clock: FixedClock) -> tuple[ReportUnhandledError, InMemoryNotifications]:
    store = InMemoryNotifications()
    return ReportUnhandledError(store, clock, SequentialIdGenerator()), store


async def test_a_first_failure_raises_an_unexpected_error_notification():
    report, store = _use_case(FixedClock(AT))

    await report("fp-1", "GET /boom", "0123456789abcdef")

    [n] = store.notifications
    assert (n.kind, n.severity, n.title) == (
        NotificationKind.UNEXPECTED_ERROR,
        Severity.ERROR,
        "Unexpected error",
    )
    assert "GET /boom" in n.message and "01234567" in n.message
    assert "89abcdef" not in n.message
    assert (n.fingerprint, n.occurrences) == ("fp-1", 1)


async def test_repeats_within_an_hour_count_instead_of_raising_again():
    clock = FixedClock(AT)
    report, store = _use_case(clock)
    await report("fp-1", "GET /boom", "aaaaaaaa")

    for _ in range(10):
        clock.advance(timedelta(minutes=5))
        await report("fp-1", "GET /boom", "bbbbbbbb")

    [n] = store.notifications
    assert n.occurrences == 11


async def test_after_an_hour_a_new_notification_is_raised():
    clock = FixedClock(AT)
    report, store = _use_case(clock)
    await report("fp-1", "GET /boom", "aaaaaaaa")

    clock.advance(timedelta(hours=1))
    await report("fp-1", "GET /boom", "bbbbbbbb")

    assert [n.occurrences for n in store.notifications] == [1, 1]


async def test_another_fingerprint_is_not_throttled():
    report, store = _use_case(FixedClock(AT))
    await report("fp-1", "GET /boom", "aaaaaaaa")
    await report("fp-2", "GET /boom", "bbbbbbbb")
    assert len(store.notifications) == 2
