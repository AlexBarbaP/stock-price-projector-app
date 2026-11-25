"""Retries, circuit breaker and daily request budget around the provider (ticket 08).

`Resilience.run` wraps one provider call (one `yfinance` round trip). Order: the breaker, then
the budget, then up to `max_attempts` attempts with exponential backoff and full jitter. Only a
`ProviderUnavailableError` (timeout, connection failure, rate limit) is retried or counts as a
failure; a `ProviderError` (unknown ticker, bad response) means the provider answered and is
raised at once. Sleep and randomness are injected so tests are instant and seeded; the breaker's
state lives in memory, the budget behind the `RequestBudget` port. No `yfinance` here and no
financial values are logged.
"""

import asyncio
import random
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import structlog

from app.marketdata.application.errors import (
    ProviderError,
    ProviderUnavailableError,
    UnavailableReason,
)
from app.marketdata.application.ports.outbound.provider_notices import ProviderNotices
from app.marketdata.application.ports.outbound.request_budget import RequestBudget
from app.shared_kernel.clock import Clock

log = structlog.get_logger("provider_resilience")

BUDGET_ZONE = ZoneInfo("Europe/Amsterdam")


@dataclass(frozen=True, slots=True)
class ResilienceConfig:
    max_attempts: int = 3
    backoff_base_seconds: float = 1.0
    backoff_cap_seconds: float = 30.0
    breaker_failure_threshold: int = 5
    breaker_cooldown: timedelta = timedelta(minutes=15)


class Resilience:
    def __init__(
        self,
        clock: Clock,
        config: ResilienceConfig = ResilienceConfig(),
        *,
        budget: RequestBudget,
        notices: ProviderNotices,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        rng: random.Random | None = None,
    ) -> None:
        self._clock = clock
        self._config = config
        self._budget = budget
        self._notices = notices
        self._generation = 0
        self._sleep = sleep
        self._rng = rng or random.Random()  # noqa: S311 (jitter, not security)
        self._failures = 0
        self._open_until: datetime | None = None
        self._trial_running = False
        self._announced_budget_day: date | None = None

    async def run[T](self, operation: Callable[[], Awaitable[T]]) -> T:
        generation, trial = self._admit()
        try:
            result = await self._attempts(operation)
        except ProviderUnavailableError as e:
            if e.reason == UnavailableReason.BUDGET_EXHAUSTED:
                self._release_trial(trial)  # no call was made: the provider's health is unknown
                await self._announce(e)
                raise
            failure = self._failed(e, generation, trial)
            await self._announce(failure)
            raise failure from e
        except ProviderError:
            # The provider answered, but that says nothing about its health: it neither closes a
            # half-open breaker nor resets the failure count. The trial slot is freed.
            self._release_trial(trial)
            raise
        except BaseException:
            self._release_trial(trial)  # cancelled: say nothing about the provider
            raise
        self._succeeded(generation, trial)
        return result

    def _release_trial(self, trial: bool) -> None:
        if trial:
            self._trial_running = False

    def _succeeded(self, generation: int, trial: bool) -> None:
        """Only the trial, or a call admitted in the current closed state, says anything."""
        if trial:
            self._trial_running = False
            self._generation += 1
            self._failures = 0
            self._open_until = None
        elif generation == self._generation:
            self._failures = 0

    def _admit(self) -> tuple[int, bool]:
        """Raise unless the breaker lets a call through; return (generation, is the trial)."""
        until = self._open_until
        if until is None:
            return self._generation, False
        if self._clock.now() < until or self._trial_running:
            raise ProviderUnavailableError(
                "The market data provider is paused after repeated failures.",
                reason=UnavailableReason.CIRCUIT_OPEN,
                until=until,
            )
        self._trial_running = True
        return self._generation, True

    def _failed(
        self, error: ProviderUnavailableError, generation: int, trial: bool
    ) -> ProviderUnavailableError:
        if not trial:
            if generation != self._generation:
                return error  # admitted before the breaker opened: already counted in the opening
            self._failures += 1
            if self._failures < self._config.breaker_failure_threshold:
                return error
        self._trial_running = False
        self._generation += 1
        until = self._clock.now() + self._config.breaker_cooldown
        self._open_until = until
        log.warning("provider_breaker_opened", until=until.isoformat())
        return ProviderUnavailableError(
            "The market data provider is paused after repeated failures.",
            reason=UnavailableReason.CIRCUIT_OPEN,
            until=until,
            announce=not trial,  # one announcement per outage: a failed trial re-opens silently
        )

    async def _announce(self, error: ProviderUnavailableError) -> None:
        """Publish an announced unavailability; a failing publish never hides the real error."""
        if not error.announce or error.reason is None:
            return
        try:
            await self._notices.unavailable(error.reason, error.until)
        except Exception:
            log.exception("provider_notice_failed", reason=error.reason)

    async def _attempts[T](self, operation: Callable[[], Awaitable[T]]) -> T:
        attempt = 0
        while True:
            attempt += 1
            await self._spend_budget()
            try:
                return await operation()
            except ProviderUnavailableError:
                if attempt >= self._config.max_attempts:
                    raise
            bound = min(
                self._config.backoff_cap_seconds,
                self._config.backoff_base_seconds * 2 ** (attempt - 1),
            )
            await self._sleep(self._rng.uniform(0, bound))

    async def _spend_budget(self) -> None:
        day = self._clock.now().astimezone(BUDGET_ZONE).date()
        if await self._budget.try_consume(day):
            return
        announce = self._announced_budget_day != day
        self._announced_budget_day = day
        midnight = datetime.combine(day + timedelta(days=1), time(0), BUDGET_ZONE)
        raise ProviderUnavailableError(
            "The daily provider request budget is spent.",
            reason=UnavailableReason.BUDGET_EXHAUSTED,
            until=midnight,
            announce=announce,
        )
