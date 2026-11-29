"""A Plan snapshot's Plan prices as of moves forward only and stays timezone-aware (ADR 0052,
review M2-5); the aggregate enforces it, not the use case."""

from datetime import UTC, datetime

import pytest

from app.shared_kernel.errors import InvalidValueError
from tests.withdrawal.test_plan_change import A, _snapshot  # pyright: ignore[reportPrivateUsage]

MONDAY = datetime(2026, 11, 23, 17, 30, tzinfo=UTC)
TUESDAY = datetime(2026, 11, 24, 17, 30, tzinfo=UTC)


def test_newer_prices_give_the_same_snapshot_with_the_prices_as_of_moved_forward() -> None:
    snapshot = _snapshot({A: 1}, {A: 1})
    first = snapshot.with_prices_confirmed(MONDAY)
    assert first is not None
    assert first.prices_as_of == MONDAY

    second = first.with_prices_confirmed(TUESDAY)

    assert second is not None
    assert second.prices_as_of == TUESDAY
    assert (second.snapshot_id, second.plan, second.inputs_fingerprint, second.created_at) == (
        snapshot.snapshot_id,
        snapshot.plan,
        snapshot.inputs_fingerprint,
        snapshot.created_at,
    )


@pytest.mark.parametrize("as_of", [MONDAY, datetime(2026, 11, 20, tzinfo=UTC)])
def test_the_same_or_older_prices_change_nothing(as_of: datetime) -> None:
    confirmed = _snapshot({A: 1}, {A: 1}).with_prices_confirmed(MONDAY)
    assert confirmed is not None

    assert confirmed.with_prices_confirmed(as_of) is None


def test_a_naive_time_is_refused() -> None:
    with pytest.raises(InvalidValueError):
        _snapshot({A: 1}, {A: 1}).with_prices_confirmed(datetime(2026, 11, 24, 17, 30))


def test_a_naive_time_is_refused_even_when_the_snapshot_has_prices() -> None:
    confirmed = _snapshot({A: 1}, {A: 1}).with_prices_confirmed(MONDAY)
    assert confirmed is not None

    with pytest.raises(InvalidValueError):
        confirmed.with_prices_confirmed(datetime(2026, 11, 24, 17, 30))
