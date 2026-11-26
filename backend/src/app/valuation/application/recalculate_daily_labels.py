"""Command: RecalculateDailyLabels, the daily recalculation of the label board (spec 12).

For each priced trading day, oldest first, every listed Symbol's label and score for the 1-month
window at its suggested period is recalculated from the closes up to that day only, and stored on
the label board unless the stored price date is newer (never backwards). On the latest day of a
run the net label changes are announced (`ValuationLabelChanged`) and the announced labels stored
in the same transaction. The latest day's Symbols, and on an earlier day those Symbols whose own
last price date it is (stragglers), then get their sell-window projections precomputed into the
cache, and each day publishes `ValuationsRecalculated` (after the precompute,
so a consumer reads warm targets). `rerun` does the same after a settings change.

One settings read, one price query, one board read and one board write for the whole batch of
days, whatever the number of Symbols; each day's models run in one call of the compute executor,
off the event loop. A Symbol whose calculation raises is skipped and counted; the rest are
stored, and the first failure is reported to the owner.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from uuid import UUID

from app.ports.compute import ComputeExecutor
from app.ports.events import DomainEvent, EventPublisher
from app.ports.ids import IdGenerator
from app.shared_kernel.clock import Clock
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.api import (
    RecalculationSource,
    ValuationLabelChanged,
    ValuationsRecalculated,
)
from app.valuation.application.ports.outbound.failure_reporter import FailureReporter
from app.valuation.application.ports.outbound.label_board_repository import LabelBoardRepository
from app.valuation.application.ports.outbound.price_series_source import (
    PriceSeriesBatchSource,
    SymbolSeries,
)
from app.valuation.application.ports.outbound.valuation_settings_repository import (
    ValuationSettingsReader,
)
from app.valuation.application.precompute_projections import PrecomputeProjections
from app.valuation.application.refresh_valuation_labels import BOARD_WINDOW, label_entry
from app.valuation.application.window_valuations import as_of, value_window
from app.valuation.domain.label_announcement import LabelAnnouncement
from app.valuation.domain.label_board import LabelEntry, ValuationLabelBoard
from app.valuation.domain.valuation_settings import ValuationSettings

SOURCE = "valuation daily recalculation"


@dataclass(frozen=True, slots=True)
class PricedDay:
    """A trading day whose prices were stored for `symbol_ids` (from `DailyPricesUpdated`)."""

    trading_day: date
    symbol_ids: tuple[SymbolId, ...]
    is_latest: bool
    job_run_id: UUID | None


@dataclass(frozen=True, slots=True)
class DailyRecalculation:
    """What a call did: Symbol-days recalculated and failed, label changes announced, and the
    projection cache entries written and pruned."""

    recalculated: int
    failed: int
    announced: int
    cache_written: int = 0
    cache_pruned: int = 0


@dataclass(slots=True)
class _Failure:
    symbol_id: SymbolId
    error: Exception
    job_run_id: UUID | None


class RecalculateDailyLabels:
    def __init__(
        self,
        prices: PriceSeriesBatchSource,
        settings: ValuationSettingsReader,
        board: LabelBoardRepository,
        events: EventPublisher,
        precompute: PrecomputeProjections,
        failures: FailureReporter,
        clock: Clock,
        ids: IdGenerator,
        compute: ComputeExecutor,
    ) -> None:
        self._prices = prices
        self._settings = settings
        self._board = board
        self._events = events
        self._precompute = precompute
        self._failures = failures
        self._clock = clock
        self._ids = ids
        self._compute = compute

    async def __call__(self, days: Sequence[PricedDay]) -> DailyRecalculation:
        if not days:
            return DailyRecalculation(0, 0, 0)
        ordered = sorted(days, key=lambda d: d.trading_day)
        symbol_ids = list(dict.fromkeys(s for d in ordered for s in d.symbol_ids))
        settings = await self._settings.get()
        held = await self._prices.full_series_batch(symbol_ids)
        return await self._process(ordered, held, settings, RecalculationSource.DAILY)

    async def rerun(self, symbol_ids: Sequence[SymbolId]) -> DailyRecalculation:
        """The recalculation after a settings change: each Symbol as of its own latest price
        date (one latest day per distinct date), then the same announcement and precompute."""
        if not symbol_ids:
            return DailyRecalculation(0, 0, 0)
        settings = await self._settings.get()
        held = await self._prices.full_series_batch(symbol_ids)
        by_date: dict[date, list[SymbolId]] = {}
        for symbol_id, series in held.items():
            by_date.setdefault(series.series.last_date, []).append(symbol_id)
        days = [PricedDay(day, tuple(ids), True, None) for day, ids in sorted(by_date.items())]
        return await self._process(days, held, settings, RecalculationSource.SETTINGS)

    async def _process(
        self,
        ordered: Sequence[PricedDay],
        held: Mapping[SymbolId, SymbolSeries],
        settings: ValuationSettings,
        source: RecalculationSource,
    ) -> DailyRecalculation:
        board = await self._board.get()
        events: list[DomainEvent] = []
        failures: list[_Failure] = []
        recalculated = announced = 0
        latest: dict[SymbolId, SymbolSeries] = {}
        for day in ordered:
            before = len(failures)
            valued = await self._value_day(board, day, held, settings)
            done = _record_day(board, day, valued, failures)
            recalculated += len(done)
            latest.update({s: held[s] for s in _to_precompute(day, held, done) if s in held})
            if day.is_latest:
                # A Symbol that failed today keeps its stored label unannounced: it may date
                # from an earlier day of the run.
                failed = {f.symbol_id for f in failures[before:]}
                announcements = board.announce(s for s in day.symbol_ids if s not in failed)
                announced += len(announcements)
                events += [self._label_changed(a, day.job_run_id) for a in announcements]
            events.append(self._recalculated(day, done, source))
        await self._board.save(board)
        precomputed = await self._precompute(latest, settings)
        for failed in precomputed.failures:
            failures.append(_Failure(failed.symbol_id, failed.error, ordered[-1].job_run_id))
        await self._events.publish_all(events)
        if failures:
            first = failures[0]
            reference = "settings" if first.job_run_id is None else str(first.job_run_id)
            await self._failures.report(first.error, SOURCE, reference)
        return DailyRecalculation(
            recalculated, len(failures), announced, precomputed.written, precomputed.pruned
        )

    async def _value_day(
        self,
        board: ValuationLabelBoard,
        day: PricedDay,
        held: Mapping[SymbolId, SymbolSeries],
        settings: ValuationSettings,
    ) -> dict[SymbolId, LabelEntry | Exception | None]:
        """The day's Symbols valued in the compute executor; one the board holds for a newer
        price date is skipped (never backwards)."""
        todo = [
            s for s in dict.fromkeys(day.symbol_ids) if not board.is_newer_than(s, day.trading_day)
        ]
        return await self._compute.run(_value_day, todo, day.trading_day, held, settings)

    def _label_changed(
        self, announcement: LabelAnnouncement, job_run_id: UUID | None
    ) -> ValuationLabelChanged:
        return ValuationLabelChanged(
            event_id=self._ids.new_id(),
            occurred_at=self._clock.now(),
            symbol_id=announcement.symbol_id.value,
            old_label=announcement.change.old,
            new_label=announcement.change.new,
            score=announcement.score,
            last_price_date=announcement.last_price_date,
            job_run_id=job_run_id,
        )

    def _recalculated(
        self, day: PricedDay, done: Sequence[SymbolId], source: RecalculationSource
    ) -> ValuationsRecalculated:
        return ValuationsRecalculated(
            event_id=self._ids.new_id(),
            occurred_at=self._clock.now(),
            trading_day=day.trading_day,
            symbol_ids=[s.value for s in done],
            is_latest=day.is_latest,
            source=source,
            job_run_id=day.job_run_id,
        )


def _to_precompute(
    day: PricedDay, held: Mapping[SymbolId, SymbolSeries], done: Sequence[SymbolId]
) -> list[SymbolId]:
    """The day's Symbols to precompute: all on a latest day, otherwise the stragglers, those
    whose own last price date is this day. The rule needs no other day of the run, so it holds
    when the days of a catch-up arrive in separate passes."""
    if day.is_latest:
        return list(done)
    return [s for s in done if s in held and held[s].series.last_date == day.trading_day]


def _value_day(
    symbol_ids: Sequence[SymbolId],
    day: date,
    held: Mapping[SymbolId, SymbolSeries],
    settings: ValuationSettings,
) -> dict[SymbolId, LabelEntry | Exception | None]:
    """The Symbols' board entries as of `day` (None: no prices or no score), or the error a
    Symbol's calculation raised. Pure model work, for the compute executor."""
    out: dict[SymbolId, LabelEntry | Exception | None] = {}
    for symbol_id in symbol_ids:
        series = held.get(symbol_id)
        past = None if series is None else as_of(series, day)
        try:
            valuation = (
                None if past is None else value_window(symbol_id, past, settings, BOARD_WINDOW)
            )
        except Exception as error:
            # One Symbol's unexpected failure must not stop the others (Grill Decision 16).
            out[symbol_id] = error
            continue
        out[symbol_id] = label_entry(valuation)
    return out


def _record_day(
    board: ValuationLabelBoard,
    day: PricedDay,
    valued: Mapping[SymbolId, LabelEntry | Exception | None],
    failures: list[_Failure],
) -> list[SymbolId]:
    """Store the day's valued Symbols on the board; the Symbols recalculated (a failed one is
    left out and counted)."""
    results: dict[SymbolId, LabelEntry | None] = {}
    for symbol_id, entry in valued.items():
        if isinstance(entry, Exception):
            failures.append(_Failure(symbol_id, entry, day.job_run_id))
        else:
            results[symbol_id] = entry
    board.record_day(day.trading_day, results)
    return list(results)
