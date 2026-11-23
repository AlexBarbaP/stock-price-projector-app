"""The dispatcher's retry policy (spec 02, Grill Decision 2): pure, no clock, no I/O."""

from datetime import timedelta

# 2**32 seconds is far beyond any sane cap; bounding the exponent keeps the float finite.
_MAX_EXPONENT = 32


def next_attempt_delay(attempt: int, base: float, cap: float) -> timedelta:
    """Wait after failed attempt `attempt` (1-based): base, 2 * base, 4 * base ... up to cap."""
    exponent = min(max(attempt - 1, 0), _MAX_EXPONENT)
    return timedelta(seconds=min(base * 2**exponent, cap))


def is_dead(attempts: int, max_attempts: int) -> bool:
    """A delivery that has failed `max_attempts` times is dead-lettered, never retried."""
    return attempts >= max_attempts
