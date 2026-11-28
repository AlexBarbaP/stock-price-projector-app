"""ReportUnhandledError (spec 02, ticket 04): throttled per fingerprint, seam 2 with fakes."""

from datetime import UTC, datetime, timedelta

import pytest

from app.notifications.application.commands.report_unhandled_error import ReportUnhandledError
from app.notifications.domain.notification import NotificationKind, Severity
from app.platform.clock import FixedClock
from app.platform.ids import SequentialIdGenerator, Uuid7Generator
from app.shared_kernel.errors import InvalidValueError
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
    assert "GET /boom" in n.message and "Reference 0123456789abcdef." in n.message
    assert (n.fingerprint, n.occurrences) == ("fp-1", 1)
    assert n.reference == "0123456789abcdef"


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


async def test_back_to_back_uuid7_run_ids_give_distinguishable_references():
    report, store = _use_case(FixedClock(AT))
    ids = Uuid7Generator()
    first, second = str(ids.new_id()), str(ids.new_id())

    await report("fp-1", "job:a", first)
    await report("fp-2", "job:a", second)

    messages = [n.message for n in store.notifications]
    assert first in messages[0] and second in messages[1]
    assert messages[0] != messages[1]


async def test_a_missing_reference_is_rejected_not_invented():
    report, store = _use_case(FixedClock(AT))

    with pytest.raises(InvalidValueError):
        await report("fp-1", "GET /boom", "")

    assert store.notifications == []
