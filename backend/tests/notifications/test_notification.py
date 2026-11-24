"""Unit tests of the Notification aggregate (spec 02, ticket 03)."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from app.notifications.domain.notification import (
    MAX_MESSAGE_LENGTH,
    MAX_TITLE_LENGTH,
    LinkScreen,
    Notification,
    NotificationKind,
    NotificationLink,
    Severity,
)
from app.shared_kernel.errors import InvalidValueError

AT = datetime(2026, 11, 23, 9, 30, tzinfo=UTC)


def _notification(
    title: str = "Background task failed after retries",
    message: str = "A handler failed.",
    created_at: datetime = AT,
) -> Notification:
    return Notification.raised(
        id=UUID(int=1),
        kind=NotificationKind.EVENT_DEAD_LETTERED,
        severity=Severity.ERROR,
        title=title,
        message=message,
        created_at=created_at,
    )


def test_a_new_notification_is_unread_with_one_occurrence():
    n = _notification()

    assert n.read_at is None
    assert n.occurrences == 1
    assert n.link is None
    assert n.source_event_id is None
    assert n.fingerprint is None


def test_marking_read_sets_read_at():
    n = _notification()

    n.mark_read(AT + timedelta(minutes=1))

    assert n.read_at == AT + timedelta(minutes=1)


def test_marking_read_again_keeps_the_first_read_at():
    n = _notification()
    n.mark_read(AT + timedelta(minutes=1))

    n.mark_read(AT + timedelta(hours=5))

    assert n.read_at == AT + timedelta(minutes=1)


def test_a_restored_read_notification_is_never_cleared():
    read_at = AT + timedelta(minutes=2)
    n = Notification(
        id=UUID(int=1),
        kind=NotificationKind.UNEXPECTED_ERROR,
        severity=Severity.WARNING,
        title="t",
        message="m",
        link=NotificationLink(LinkScreen.SYMBOL, "abc"),
        created_at=AT,
        read_at=read_at,
        source_event_id=None,
        fingerprint="fp",
        occurrences=3,
    )

    n.mark_read(AT + timedelta(days=1))
    n.record_occurrence(AT + timedelta(days=1))

    assert n.read_at == read_at
    assert n.occurrences == 4


def test_recording_an_occurrence_counts_it():
    n = _notification()

    n.record_occurrence(AT + timedelta(minutes=5))
    n.record_occurrence(AT + timedelta(minutes=6))

    assert n.occurrences == 3


def test_an_occurrence_before_the_notification_was_created_is_rejected():
    n = _notification()

    with pytest.raises(InvalidValueError):
        n.record_occurrence(AT - timedelta(seconds=1))

    assert n.occurrences == 1


@pytest.mark.parametrize("title", ["", "   ", "x" * (MAX_TITLE_LENGTH + 1)])
def test_a_title_must_be_non_empty_and_bounded(title: str):
    with pytest.raises(InvalidValueError):
        _notification(title=title)


@pytest.mark.parametrize("message", ["", "  \n", "x" * (MAX_MESSAGE_LENGTH + 1)])
def test_a_message_must_be_non_empty_and_bounded(message: str):
    with pytest.raises(InvalidValueError):
        _notification(message=message)


def test_title_and_message_at_the_limit_are_accepted():
    n = _notification(title="x" * MAX_TITLE_LENGTH, message="y" * MAX_MESSAGE_LENGTH)

    assert len(n.title) == MAX_TITLE_LENGTH


def test_occurrences_must_be_at_least_one():
    with pytest.raises(InvalidValueError):
        Notification(
            id=UUID(int=1),
            kind=NotificationKind.UNEXPECTED_ERROR,
            severity=Severity.ERROR,
            title="t",
            message="m",
            link=None,
            created_at=AT,
            read_at=None,
            source_event_id=None,
            fingerprint=None,
            occurrences=0,
        )


def test_timestamps_must_be_timezone_aware():
    with pytest.raises(InvalidValueError):
        _notification(created_at=datetime(2026, 11, 23, 9, 30))
