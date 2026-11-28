"""Command: backfill a Symbol's full daily price history from the first trading day.

`pending` (or `backfilling`, `failed`, after a restart) -> `backfilling` -> `complete`, or
`failed` with `PriceUpdateFailed` (scope `backfill`). Each step commits on its own: the
`backfilling` state is visible while the provider is called, and `PricesUpdated` is published in
the transaction of the last write. Re-running it stores no duplicates. A Symbol that is already
`complete` (a redelivered `SymbolAdded`) is left alone, unless the call asks to fill its Quoted
closes: then it is backfilled again (`complete` -> `backfilling` -> `complete` or `failed`,
reported the same way; a provider with no history at all leaves it `complete`, with no
failure) and the stored days get both closes (ADR 0055). The history is cut at the
newest trading day whose job time has passed, so no unfinished day's bar is stored.
"""

from datetime import date

import structlog

from app.marketdata.application.api import FailureReason, PricesUpdated, PriceUpdateFailed
from app.marketdata.application.errors import ProviderError, ProviderUnavailableError
from app.marketdata.application.ports.outbound.backfill_units import BackfillUnits
from app.marketdata.application.ports.outbound.market_data_provider import MarketDataProvider
from app.marketdata.domain.price import PriceBar, bars_through
from app.marketdata.domain.symbol import BackfillState
from app.marketdata.domain.trading_calendar import TradingCalendar
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.shared_kernel.symbol_id import SymbolId

# Earlier than any listing: the provider returns history from the Symbol's first trading day.
EARLIEST_HISTORY_DAY = date(1970, 1, 1)

REASON_PROVIDER_ERROR = FailureReason.PROVIDER_ERROR
REASON_PROVIDER_UNAVAILABLE = FailureReason.PROVIDER_UNAVAILABLE
REASON_NO_HISTORY = FailureReason.NO_HISTORY

log = structlog.get_logger("backfill")


def unavailable_reason(error: ProviderUnavailableError) -> FailureReason:
    """The failure code of an unavailable provider: the refusal (budget, breaker) when known."""
    if error.reason is None:
        return REASON_PROVIDER_UNAVAILABLE
    return FailureReason(error.reason.value)


class InFlightBackfills:
    """The Symbols being backfilled right now in this process.

    Shared by every `BackfillPriceHistory` of one app, so the startup resume, a `SymbolAdded`
    job and the daily run's resume never backfill one Symbol at once: the later one skips.
    """

    def __init__(self) -> None:
        self._running: set[SymbolId] = set()

    def claim(self, symbol_id: SymbolId) -> bool:
        if symbol_id in self._running:
            return False
        self._running.add(symbol_id)
        return True

    def release(self, symbol_id: SymbolId) -> None:
        self._running.discard(symbol_id)


class BackfillPriceHistory:
    def __init__(
        self,
        provider: MarketDataProvider,
        units: BackfillUnits,
        clock: Clock,
        ids: IdGenerator,
        calendar: TradingCalendar,
        in_flight: InFlightBackfills,
    ) -> None:
        self._in_flight = in_flight
        self._provider = provider
        self._units = units
        self._clock = clock
        self._ids = ids
        self._calendar = calendar

    async def __call__(self, symbol_id: SymbolId, *, fill_quoted_closes: bool = False) -> int:
        """The provider calls made: 0 when skipped, else 1.

        A Symbol that no longer exists is skipped (it may be removed while queued), and so is
        one that is already being backfilled, or already complete unless `fill_quoted_closes`.
        """
        if not self._in_flight.claim(symbol_id):
            return 0
        try:
            return await self._run(symbol_id, fill_quoted_closes)
        finally:
            self._in_flight.release(symbol_id)

    async def _run(self, symbol_id: SymbolId, fill_quoted_closes: bool) -> int:
        refill = False  # a complete Symbol being backfilled again to fill its Quoted closes
        async with self._units.begin() as scope:
            symbol = await scope.symbols.get(symbol_id)
            if symbol is None:
                return 0
            if symbol.backfill_state is not BackfillState.COMPLETE:
                symbol.start_backfill()
            elif fill_quoted_closes:
                symbol.restart_backfill()
                refill = True
            else:
                return 0
            await scope.symbols.update(symbol)
            settings = await scope.settings.get()
        try:
            history = await self._provider.daily_history(symbol.ticker, EARLIEST_HISTORY_DAY)
        except ProviderUnavailableError as e:
            # The refusal reason (budget, breaker) is logged and carried by the event.
            log.warning("backfill_provider_unavailable", refusal=e.reason and e.reason.value)
            await self._fail(symbol_id, unavailable_reason(e))
            return 1
        except ProviderError:
            await self._fail(symbol_id, REASON_PROVIDER_ERROR)
            return 1
        # Never store the bar of a day that is not due yet: the daily job fetches it.
        newest_due = self._calendar.latest_due_day(self._clock.now(), settings.job_time)
        bars = bars_through(history, newest_due)
        if not bars and refill:
            await self._keep_history(symbol_id, newest_due)
            return 1
        if not bars:
            await self._fail(symbol_id, REASON_NO_HISTORY)
            return 1
        # A stored day after the provider's newest bar is asked for again at the next start.
        await self._complete(symbol_id, bars, attempted_through=max(bar.day for bar in bars))
        return 1

    async def _keep_history(self, symbol_id: SymbolId, attempted_through: date) -> None:
        """A provider with no history at all for a complete Symbol (delisted) cannot fill its
        Quoted closes: record the attempt and keep the Symbol complete, without a failure."""
        async with self._units.begin() as scope:
            symbol = await scope.symbols.get(symbol_id, for_update=True)
            if symbol is None:
                return
            await scope.prices.mark_quoted_fill_attempted(symbol_id, attempted_through)
            symbol.keep_history_after_empty_refill()
            await scope.symbols.update(symbol)

    async def _complete(
        self, symbol_id: SymbolId, bars: list[PriceBar], *, attempted_through: date
    ) -> None:
        first_day = min(bar.day for bar in bars)
        last_day = max(bar.day for bar in bars)
        async with self._units.begin() as scope:
            # The provider call ran outside any transaction: the Symbol may be gone by now.
            symbol = await scope.symbols.get(symbol_id, for_update=True)
            if symbol is None:
                return
            await scope.prices.upsert(symbol.symbol_id, bars)
            # A stored day the provider did not give a Quoted close for is not asked for again.
            await scope.prices.mark_quoted_fill_attempted(symbol.symbol_id, attempted_through)
            symbol.complete_backfill(first_day, self._clock.now())
            await scope.symbols.update(symbol)
            await scope.publisher.publish(
                PricesUpdated(
                    event_id=self._ids.new_id(),
                    occurred_at=self._clock.now(),
                    symbol_id=symbol.symbol_id.value,
                    last_price_date=last_day,
                )
            )

    async def _fail(self, symbol_id: SymbolId, reason: FailureReason) -> None:
        async with self._units.begin() as scope:
            symbol = await scope.symbols.get(symbol_id, for_update=True)
            if symbol is None:
                return
            symbol.fail_backfill()
            await scope.symbols.update(symbol)
            await scope.publisher.publish(
                PriceUpdateFailed(
                    event_id=self._ids.new_id(),
                    occurred_at=self._clock.now(),
                    scope="backfill",
                    symbol_ids=[symbol.symbol_id.value],
                    reason=reason,
                    data_as_of=None,
                )
            )
