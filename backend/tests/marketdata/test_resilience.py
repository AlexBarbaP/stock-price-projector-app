"""Retries, circuit breaker and daily budget around the provider call (no network, no sleeping)."""

import asyncio
import random
from datetime import UTC, date, datetime, timedelta

import pytest

from app.marketdata.adapters.outbound.resilience import Resilience, ResilienceConfig
from app.marketdata.application.errors import (
    ProviderError,
    ProviderUnavailableError,
    UnavailableReason,
)
from app.platform.clock import FixedClock
from tests.marketdata.fakes import RecordingNotices

NOW = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)


class MemoryBudget:
    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.used: dict[date, int] = {}

    async def try_consume(self, day: date) -> bool:
        if self.used.get(day, 0) >= self.limit:
            return False
        self.used[day] = self.used.get(day, 0) + 1
        return True


class Naps:
    def __init__(self) -> None:
        self.slept: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.slept.append(seconds)


class Flaky:
    """An operation that raises `failures` times, then returns "ok"."""

    def __init__(self, failures: int, error: Exception | None = None) -> None:
        self.failures = failures
        self.calls = 0
        self.error = error or ProviderUnavailableError("down")

    async def __call__(self) -> str:
        self.calls += 1
        if self.calls <= self.failures:
            raise self.error
        return "ok"


def build(
    clock: FixedClock | None = None,
    budget: MemoryBudget | None = None,
    naps: Naps | None = None,
    notices: RecordingNotices | None = None,
) -> Resilience:
    return Resilience(
        clock or FixedClock(NOW),
        ResilienceConfig(),
        budget=budget or MemoryBudget(10_000),
        notices=notices or RecordingNotices(),
        sleep=naps or Naps(),
        rng=random.Random(7),  # noqa: S311
    )


async def test_a_transient_failure_is_retried_until_it_works() -> None:
    op = Flaky(failures=2)
    assert await build().run(op) == "ok"
    assert op.calls == 3


async def test_three_attempts_at_most() -> None:
    op = Flaky(failures=99)
    with pytest.raises(ProviderUnavailableError):
        await build().run(op)
    assert op.calls == 3


async def test_backoff_is_full_jitter_within_the_exponential_bound() -> None:
    naps = Naps()
    with pytest.raises(ProviderUnavailableError):
        await build(naps=naps).run(Flaky(failures=99))
    first, second = naps.slept
    assert 0 <= first <= 1.0
    assert 0 <= second <= 2.0
    # seeded: the same seed gives the same sleeps
    again = Naps()
    with pytest.raises(ProviderUnavailableError):
        await build(naps=again).run(Flaky(failures=99))
    assert again.slept == naps.slept


async def test_the_backoff_bound_is_capped_at_thirty_seconds() -> None:
    naps = Naps()
    config = ResilienceConfig(max_attempts=10)
    resilience = Resilience(
        FixedClock(NOW),
        config,
        budget=MemoryBudget(10_000),
        notices=RecordingNotices(),
        sleep=naps,
        rng=random.Random(1),  # noqa: S311
    )
    with pytest.raises(ProviderUnavailableError):
        await resilience.run(Flaky(failures=99))
    assert len(naps.slept) == 9
    assert max(naps.slept) <= 30.0


async def test_a_provider_error_is_not_retried() -> None:
    op = Flaky(failures=99, error=ProviderError("unknown ticker"))
    with pytest.raises(ProviderError):
        await build().run(op)
    assert op.calls == 1


async def _fail_calls(resilience: Resilience, count: int) -> None:
    for _ in range(count):
        with pytest.raises(ProviderUnavailableError):
            await resilience.run(Flaky(failures=99))


async def test_the_breaker_opens_after_five_consecutive_failed_calls_and_announces_once() -> None:
    resilience = build()
    await _fail_calls(resilience, 4)
    op = Flaky(failures=0)
    assert await resilience.run(op) == "ok"  # a success resets the count
    await _fail_calls(resilience, 4)
    with pytest.raises(ProviderUnavailableError) as opening:
        await resilience.run(Flaky(failures=99))
    assert opening.value.reason == UnavailableReason.CIRCUIT_OPEN
    assert opening.value.announce is True
    assert opening.value.until == NOW + timedelta(minutes=15)

    untouched = Flaky(failures=0)
    with pytest.raises(ProviderUnavailableError) as refused:
        await resilience.run(untouched)
    assert untouched.calls == 0
    assert refused.value.reason == UnavailableReason.CIRCUIT_OPEN
    assert refused.value.announce is False


async def test_the_breaker_half_opens_after_fifteen_minutes_and_closes_on_success() -> None:
    clock = FixedClock(NOW)
    resilience = build(clock)
    await _fail_calls(resilience, 5)
    clock.advance(timedelta(minutes=14, seconds=59))
    with pytest.raises(ProviderUnavailableError):
        await resilience.run(Flaky(failures=0))
    clock.advance(timedelta(seconds=1))
    assert await resilience.run(Flaky(failures=0)) == "ok"
    assert await resilience.run(Flaky(failures=0)) == "ok"  # closed again


async def test_a_failed_trial_call_reopens_the_breaker_without_announcing_again() -> None:
    clock = FixedClock(NOW)
    notices = RecordingNotices()
    resilience = build(clock, notices=notices)
    await _fail_calls(resilience, 5)
    clock.advance(timedelta(minutes=15))
    with pytest.raises(ProviderUnavailableError) as trial:
        await resilience.run(Flaky(failures=99))
    assert trial.value.reason == UnavailableReason.CIRCUIT_OPEN
    assert trial.value.announce is False  # one announcement per outage
    assert len(notices.announced) == 1
    with pytest.raises(ProviderUnavailableError) as refused:
        await resilience.run(Flaky(failures=0))
    assert refused.value.announce is False


async def test_the_budget_refuses_call_501_and_resets_the_next_day() -> None:
    clock = FixedClock(NOW)
    resilience = build(clock, MemoryBudget(500))
    for _ in range(500):
        assert await resilience.run(Flaky(failures=0)) == "ok"
    untouched = Flaky(failures=0)
    with pytest.raises(ProviderUnavailableError) as first:
        await resilience.run(untouched)
    assert untouched.calls == 0
    assert first.value.reason == UnavailableReason.BUDGET_EXHAUSTED
    assert first.value.announce is True
    # 2026-11-24 12:00 UTC is 13:00 in Amsterdam: the budget day ends at 23:00 UTC
    assert first.value.until == datetime(2026, 11, 24, 23, 0, tzinfo=UTC)
    with pytest.raises(ProviderUnavailableError) as second:
        await resilience.run(untouched)
    assert second.value.announce is False  # once per day

    clock.advance(timedelta(hours=11))  # 00:00 in Amsterdam
    assert await resilience.run(Flaky(failures=0)) == "ok"


async def test_every_attempt_counts_against_the_budget() -> None:
    budget = MemoryBudget(500)
    await build(budget=budget).run(Flaky(failures=2))
    assert budget.used == {date(2026, 11, 24): 3}


async def test_the_budget_day_is_the_amsterdam_day() -> None:
    budget = MemoryBudget(500)
    clock = FixedClock(datetime(2026, 11, 24, 23, 30, tzinfo=UTC))  # 00:30 on the 25th
    await build(clock, budget).run(Flaky(failures=0))
    assert list(budget.used) == [date(2026, 11, 25)]


class Gated:
    """An operation that waits for `release()`, then fails (or succeeds)."""

    def __init__(self, fails: bool = True) -> None:
        self.fails = fails
        self.started = asyncio.Event()
        self._gate = asyncio.Event()

    def release(self) -> None:
        self._gate.set()

    async def __call__(self) -> str:
        self.started.set()
        await self._gate.wait()
        if self.fails:
            raise ProviderUnavailableError("down")
        return "ok"


async def test_concurrent_failing_calls_announce_one_opening_once() -> None:
    notices = RecordingNotices()
    resilience = build(notices=notices)
    await _fail_calls(resilience, 3)
    results = await asyncio.gather(
        *(resilience.run(Flaky(failures=99)) for _ in range(4)), return_exceptions=True
    )
    assert all(isinstance(r, ProviderUnavailableError) for r in results)
    assert [reason for reason, _ in notices.announced] == [UnavailableReason.CIRCUIT_OPEN]
    assert [r.announce for r in results if isinstance(r, ProviderUnavailableError)].count(True) == 1


async def test_the_announcement_is_published_by_the_resilience_itself() -> None:
    notices = RecordingNotices()
    resilience = build(notices=notices)
    await _fail_calls(resilience, 5)
    assert len(notices.announced) == 1
    assert notices.announced[0][1] == NOW + timedelta(minutes=15)


async def test_a_budget_refusal_is_announced_once_per_day_by_the_resilience() -> None:
    notices = RecordingNotices()
    resilience = build(budget=MemoryBudget(0), notices=notices)
    for _ in range(3):
        with pytest.raises(ProviderUnavailableError):
            await resilience.run(Flaky(failures=0))
    assert [reason for reason, _ in notices.announced] == [UnavailableReason.BUDGET_EXHAUSTED]


async def test_a_failing_notice_publish_does_not_hide_the_provider_error() -> None:
    class Broken:
        async def unavailable(self, reason: UnavailableReason, until: datetime | None) -> None:
            raise RuntimeError("database down")

    resilience = Resilience(
        FixedClock(NOW),
        ResilienceConfig(),
        budget=MemoryBudget(10_000),
        notices=Broken(),
        sleep=Naps(),
        rng=random.Random(1),  # noqa: S311
    )
    await _fail_calls(resilience, 4)
    with pytest.raises(ProviderUnavailableError) as opening:
        await resilience.run(Flaky(failures=99))
    assert opening.value.reason == UnavailableReason.CIRCUIT_OPEN


async def test_a_stale_in_flight_failure_does_not_reopen_the_breaker_or_free_the_trial() -> None:
    clock = FixedClock(NOW)
    notices = RecordingNotices()
    resilience = build(clock, notices=notices)
    stale = Gated()
    stale_task = asyncio.create_task(resilience.run(stale))
    await stale.started.wait()  # admitted while the breaker was closed
    await _fail_calls(resilience, 5)
    assert len(notices.announced) == 1
    clock.advance(timedelta(minutes=15))
    trial = Gated(fails=False)
    trial_task = asyncio.create_task(resilience.run(trial))
    await trial.started.wait()  # the half-open trial is running

    stale.release()
    with pytest.raises(ProviderUnavailableError) as late:
        await stale_task
    assert late.value.announce is False
    assert len(notices.announced) == 1
    second = Flaky(failures=0)
    with pytest.raises(ProviderUnavailableError):
        await resilience.run(second)  # the trial still holds the half-open slot
    assert second.calls == 0

    trial.release()
    assert await trial_task == "ok"
    assert await resilience.run(Flaky(failures=0)) == "ok"  # closed by the trial


async def test_a_provider_error_does_not_reset_the_failure_count() -> None:
    resilience = build()
    await _fail_calls(resilience, 4)
    with pytest.raises(ProviderError):
        await resilience.run(Flaky(failures=99, error=ProviderError("unknown ticker")))
    with pytest.raises(ProviderUnavailableError) as opening:
        await resilience.run(Flaky(failures=99))
    assert opening.value.reason == UnavailableReason.CIRCUIT_OPEN  # the fifth failure still opens


async def test_a_provider_error_on_the_trial_does_not_close_the_breaker() -> None:
    clock = FixedClock(NOW)
    resilience = build(clock)
    await _fail_calls(resilience, 5)
    clock.advance(timedelta(minutes=15))
    with pytest.raises(ProviderError):
        await resilience.run(Flaky(failures=99, error=ProviderError("unknown ticker")))
    probe = Flaky(failures=99)
    with pytest.raises(ProviderUnavailableError) as again:
        await resilience.run(probe)  # still half-open: the next call is the trial
    assert probe.calls == 3 and again.value.reason == UnavailableReason.CIRCUIT_OPEN
