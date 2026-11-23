"""The dispatcher's retry policy (spec 02, Grill Decision 2), as pure functions."""

from datetime import timedelta

import pytest

from app.platform.events.retry import is_dead, next_attempt_delay


@pytest.mark.parametrize(
    ("attempt", "seconds"),
    [(1, 1), (2, 2), (3, 4), (4, 8), (8, 128), (9, 256), (10, 300), (11, 300), (5000, 300)],
)
def test_the_delay_doubles_from_the_base_and_is_capped(attempt: int, seconds: int):
    assert next_attempt_delay(attempt, base=1, cap=300) == timedelta(seconds=seconds)


def test_the_delay_follows_another_base():
    assert next_attempt_delay(3, base=0.5, cap=300) == timedelta(seconds=2)


@pytest.mark.parametrize(("attempts", "dead"), [(1, False), (4, False), (5, True), (6, True)])
def test_a_delivery_is_dead_after_its_fifth_failed_attempt(attempts: int, dead: bool):
    assert is_dead(attempts, max_attempts=5) is dead
