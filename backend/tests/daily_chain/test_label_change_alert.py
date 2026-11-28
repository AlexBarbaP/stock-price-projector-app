"""Seam 1 of spec 12 ticket 02: `DailyPricesUpdated` -> daily label recalculation -> "Valuation
label changed" notification, on the migrated database with the dispatcher drained.

Every fake Symbol follows one gentle trend with a small wobble (on price); a flipping Symbol
closes 20% higher on Wednesday, which makes it overpriced.
"""

from collections import Counter
from collections.abc import AsyncIterator, Sequence
from datetime import date, timedelta
from typing import Any
from uuid import UUID

import numpy as np
import pytest
from httpx import AsyncClient
from sqlalchemy import text

from app.marketdata.application.api import DailyPricesUpdated, PricesUpdated
from app.notifications.adapters.inbound.events import subscriptions as notifications_subscriptions
from app.platform.events.outbox import OutboxEventPublisher
from app.ports.events import DomainEvent, Subscription
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.adapters.inbound.events import subscriptions as valuation_subscriptions
from app.valuation.application import recalculate_daily_labels, window_valuations
from app.valuation.domain.horizon import Horizon
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.models import ModelRunner
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.valuation_settings import ValuationSettings
from tests.support.daily_chain import FRIDAY, MON, TUE, WED, WEDNESDAY_EVENING, DailyChain
from tests.support.n_plus_one import query_budget

HISTORY_START = date(2024, 11, 25)
FLIPPED = "Flipping Fund"
BROKEN_CLOSE = "66.6600"


class ChainUnderTest:
    """The daily chain with valuation's and notifications' real subscriptions."""

    def __init__(self, chain: DailyChain) -> None:
        self.chain = chain
        self._event_n = 0
        state = chain.app.state
        subs: list[Subscription[Any]] = [
            *valuation_subscriptions(
                chain.marketdata,
                failures=lambda: state.error_reporter,
                ids=state.ids,
                on_commit=lambda: None,
                compute=state.compute,
            ),
            *notifications_subscriptions(chain.marketdata),
        ]
        chain.with_subscriptions(subs)

    async def symbols(self, count: int, last: date = TUE) -> list[SymbolId]:
        """`count` Symbols with weekday closes from two years back up to `last` (Tuesday)."""
        ids = await self.chain.seed_symbols(count, last_run_day=None)
        async with self.chain.engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close)"
                    " SELECT s.id, d::date, round((100 + 0.02 * (d::date - CAST(:start AS date))"
                    " + 0.5 * sin((d::date - CAST(:start AS date)) / 7.0))::numeric, 4)"
                    " FROM marketdata.symbol s,"
                    " generate_series(CAST(:start AS date), CAST(:last AS date), '1 day') d"
                    " WHERE extract(isodow from d) < 6"
                ),
                {"start": HISTORY_START, "last": last},
            )
        return ids

    async def name(self, symbol_id: SymbolId, name: str) -> None:
        async with self.chain.engine.begin() as conn:
            await conn.execute(
                text("UPDATE marketdata.symbol SET name = :name WHERE id = :id"),
                {"name": name, "id": symbol_id.value},
            )

    async def wednesday(self, *, jump: Sequence[SymbolId] = (), close: str | None = None) -> None:
        """Wednesday's close for every Symbol: a hair above Tuesday's (on price), 20% higher for
        `jump`, or `close` for those when given."""
        async with self.chain.engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close)"
                    " SELECT symbol_id, CAST(:wed AS date), round(adjusted_close"
                    " * CASE WHEN symbol_id = ANY(:jump) THEN 1.2 ELSE 1.0005 END, 4)"
                    " FROM marketdata.price_daily WHERE day = CAST(:tue AS date)"
                ),
                {"wed": WED, "tue": TUE, "jump": [s.value for s in jump]},
            )
            if close is not None:
                await conn.execute(
                    text(
                        "UPDATE marketdata.price_daily SET adjusted_close = CAST(:close AS numeric)"
                        " WHERE day = CAST(:wed AS date) AND symbol_id = ANY(:ids)"
                    ),
                    {"close": close, "wed": WED, "ids": [s.value for s in jump]},
                )

    def event(
        self, day: date, ids: Sequence[SymbolId], *, is_latest: bool = True, n: int | None = None
    ) -> DailyPricesUpdated:
        self._event_n += 1
        return DailyPricesUpdated(
            event_id=UUID(int=(12 << 100) | (n or self._event_n)),
            occurred_at=WEDNESDAY_EVENING,
            trading_day=day,
            symbol_ids=[s.value for s in ids],
            is_latest=is_latest,
            job_run_id=UUID(int=(12 << 96) | (n or self._event_n)),
        )

    def backfilled(self, ids: Sequence[SymbolId]) -> list[PricesUpdated]:
        """A completed backfill for each Symbol, an hour after the daily events."""
        self._event_n += 1
        return [
            PricesUpdated(
                event_id=UUID(int=(13 << 100) | (self._event_n << 16) | n),
                occurred_at=WEDNESDAY_EVENING + timedelta(hours=1),
                symbol_id=s.value,
                last_price_date=WED,
            )
            for n, s in enumerate(ids)
        ]

    async def publish(self, *events: DomainEvent) -> None:
        async with self.chain.app.state.session_factory() as session, session.begin():
            await OutboxEventPublisher(session, "marketdata").publish_all(events)
        with query_budget():
            await self.chain.drain()

    async def labels(self) -> dict[UUID, tuple[str, date, str | None]]:
        async with self.chain.engine.connect() as conn:
            rows = await conn.execute(
                text(
                    "SELECT b.symbol_id, b.label, b.last_price_date, a.announced_label"
                    " FROM valuation.label_board b"
                    " LEFT JOIN valuation.label_announcement a USING (symbol_id)"
                )
            )
            return {r[0]: (r[1], r[2], r[3]) for r in rows}

    async def notifications(self, kind: str = "valuation_label_changed") -> list[Any]:
        async with self.chain.engine.connect() as conn:
            rows = await conn.execute(
                text(
                    "SELECT title, message, severity, link_screen, link_id"
                    " FROM notifications.notification WHERE kind = :kind ORDER BY message"
                ),
                {"kind": kind},
            )
            return list(rows)

    async def recalculated(self) -> dict[date, int]:
        """Symbols listed by each `ValuationsRecalculated` event, by trading day."""
        async with self.chain.engine.connect() as conn:
            rows = await conn.execute(
                text(
                    "SELECT payload FROM valuation.outbox"
                    " WHERE event_type = 'valuation.ValuationsRecalculated'"
                )
            )
            return {date.fromisoformat(r[0]["trading_day"]): len(r[0]["symbol_ids"]) for r in rows}

    async def announcements(self) -> dict[UUID, tuple[str, date]]:
        async with self.chain.engine.connect() as conn:
            rows = await conn.execute(
                text(
                    "SELECT symbol_id, announced_label, last_price_date"
                    " FROM valuation.label_announcement"
                )
            )
            return {r[0]: (r[1], r[2]) for r in rows}

    async def without_prices(self, symbol_id: SymbolId) -> list[Any]:
        """Take every close of the Symbol away (it has no score); returns them for `restore`."""
        async with self.chain.engine.begin() as conn:
            rows = await conn.execute(
                text(
                    "DELETE FROM marketdata.price_daily WHERE symbol_id = :id"
                    " RETURNING symbol_id, day, adjusted_close"
                ),
                {"id": symbol_id.value},
            )
            return [{"symbol_id": r[0], "day": r[1], "adjusted_close": r[2]} for r in rows]

    async def restore(self, closes: list[Any]) -> None:
        async with self.chain.engine.begin() as conn:
            await conn.execute(
                text(
                    "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close)"
                    " VALUES (:symbol_id, :day, :adjusted_close)"
                ),
                closes,
            )

    async def announced_tuesday(self, ids: Sequence[SymbolId]) -> None:
        """Tuesday as the latest day: every Symbol's first label, announced silently."""
        await self.publish(self.event(TUE, ids))
        assert await self.notifications() == []


@pytest.fixture
async def chain(daily_chain: DailyChain) -> AsyncIterator[ChainUnderTest]:
    yield ChainUnderTest(daily_chain)


@pytest.fixture
async def portfolio_cleanup(daily_chain: DailyChain) -> AsyncIterator[None]:
    yield
    async with daily_chain.engine.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE portfolio.ledger, portfolio.transaction, portfolio.outbox,"
                " portfolio.outbox_delivery"
            )
        )


async def test_a_label_flip_creates_one_notification_naming_the_symbol(
    chain: ChainUnderTest,
) -> None:
    ids = await chain.symbols(5)
    flipping = ids[2]
    await chain.name(flipping, FLIPPED)
    await chain.announced_tuesday(ids)
    assert {v[0] for v in (await chain.labels()).values()} == {"on_price"}

    await chain.wednesday(jump=[flipping])
    log = chain.chain.statements()
    await chain.publish(chain.event(WED, ids))

    assert log.count("from marketdata.price_daily") == 1
    assert log.count("from valuation.label_board") == 1
    assert log.count("from marketdata.symbol") == 1
    [(title, message, severity, screen, link_id)] = await chain.notifications()
    assert title == "Valuation label changed"
    assert message.startswith(f"{FLIPPED}: on price → overpriced (score +")
    assert (severity, screen, link_id) == ("info", "symbol", str(flipping.value))
    labels = await chain.labels()
    assert labels[flipping.value] == ("overpriced", WED, "overpriced")
    assert all(labels[s.value][2] == "on_price" for s in ids if s != flipping)


async def test_the_same_event_twice_and_a_second_event_for_the_day_give_one_notification(
    chain: ChainUnderTest,
) -> None:
    ids = await chain.symbols(2)
    await chain.announced_tuesday(ids)
    await chain.wednesday(jump=[ids[0]])
    wednesday = chain.event(WED, ids)

    await chain.publish(wednesday)
    async with chain.chain.engine.begin() as conn:  # the delivery runs again
        await conn.execute(
            text("UPDATE marketdata.outbox_delivery SET status = 'pending', attempts = 0")
        )
    await chain.chain.drain()
    await chain.publish(chain.event(WED, ids))

    assert len(await chain.notifications()) == 1


async def test_a_held_and_a_not_held_symbol_both_raise_label_notifications(
    chain: ChainUnderTest, logged_in_client: AsyncClient, portfolio_cleanup: None
) -> None:
    held, watched = await chain.symbols(2)
    await chain.name(held, "Held Fund")
    await chain.name(watched, "Watched Fund")
    bought = await logged_in_client.post(
        "/api/v1/transactions",
        json={
            "type": "buy",
            "trade_date": "2026-11-02",
            "symbol_id": str(held.value),
            "quantity": "3",
            "price": "100",
            "fees": "1",
        },
    )
    assert bought.status_code == 201, bought.text
    await chain.announced_tuesday([held, watched])

    await chain.wednesday(jump=[held, watched])
    await chain.publish(chain.event(WED, [held, watched]))

    messages = [n[1] for n in await chain.notifications()]
    assert [m.split(":")[0] for m in messages] == ["Held Fund", "Watched Fund"]


async def test_an_older_trading_day_after_a_newer_one_leaves_the_newer_label(
    chain: ChainUnderTest,
) -> None:
    ids = await chain.symbols(1)
    await chain.wednesday(jump=ids)

    await chain.publish(chain.event(WED, ids))
    await chain.publish(chain.event(TUE, ids))

    assert (await chain.labels())[ids[0].value][:2] == ("overpriced", WED)


async def test_a_catch_up_recalculates_each_day_and_announces_only_the_net_change(
    chain: ChainUnderTest,
) -> None:
    ids = await chain.symbols(4)
    await chain.publish(chain.event(FRIDAY, ids))  # announced as of Friday, before the gap
    assert {v[1] for v in (await chain.labels()).values()} == {FRIDAY}
    await chain.wednesday(jump=ids[:1])

    await chain.publish(
        chain.event(MON, ids, is_latest=False),
        chain.event(TUE, ids, is_latest=False),
        chain.event(WED, ids),
    )

    assert len(await chain.notifications()) == 1
    assert (await chain.labels())[ids[1].value][1] == WED


async def test_a_symbol_that_raises_is_skipped_and_reported_and_the_others_are_stored(
    chain: ChainUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = await chain.symbols(3)
    broken = ids[0]
    await chain.wednesday(jump=[broken], close=BROKEN_CLOSE)
    real = window_valuations.model_runners

    def failing_on_the_broken_close(settings: ValuationSettings) -> dict[ModelId, ModelRunner]:
        def wrap(run: ModelRunner) -> ModelRunner:
            def runner(
                series: PriceSeries, horizon: Horizon, min_points: int, rng: np.random.Generator
            ) -> ModelResult:
                if f"{series.last_close:.4f}" == BROKEN_CLOSE:
                    raise RuntimeError("model blew up")
                return run(series, horizon, min_points, rng)

            return runner

        return {model: wrap(run) for model, run in real(settings).items()}

    monkeypatch.setattr(window_valuations, "model_runners", failing_on_the_broken_close)

    await chain.publish(chain.event(WED, ids))

    labels = await chain.labels()
    assert set(labels) == {ids[1].value, ids[2].value}
    assert len(await chain.notifications("unexpected_error")) == 1


async def test_a_refresh_after_the_daily_run_in_one_pass_keeps_the_announced_label(
    chain: ChainUnderTest,
) -> None:
    ids = await chain.symbols(2)
    flipping = ids[0]
    await chain.announced_tuesday(ids)
    await chain.wednesday(jump=[flipping])

    await chain.publish(chain.event(WED, ids), *chain.backfilled(ids))

    assert len(await chain.notifications()) == 1
    assert (await chain.labels())[flipping.value] == ("overpriced", WED, "overpriced")
    await chain.publish(chain.event(WED, ids))
    assert len(await chain.notifications()) == 1


async def test_a_failed_batch_retried_wednesday_then_tuesday_never_moves_a_label_backwards(
    chain: ChainUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = await chain.symbols(1)
    await chain.announced_tuesday(ids)
    await chain.wednesday(jump=ids)
    # The Symbol's Tuesday close changes between the runs, so a recomputed Tuesday differs from
    # the stored one and a stale read of the board would write it over Wednesday's label.
    async with chain.chain.engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE marketdata.price_daily SET adjusted_close = 10"
                " WHERE day = CAST(:tue AS date) AND symbol_id = :id"
            ),
            {"tue": TUE, "id": ids[0].value},
        )
    real = recalculate_daily_labels.RecalculateDailyLabels.__call__

    async def failing_as_a_batch(
        self: recalculate_daily_labels.RecalculateDailyLabels,
        days: Sequence[recalculate_daily_labels.PricedDay],
    ) -> recalculate_daily_labels.DailyRecalculation:
        if len(days) > 1:
            raise RuntimeError("the batch blew up")
        return await real(self, days)

    monkeypatch.setattr(
        recalculate_daily_labels.RecalculateDailyLabels, "__call__", failing_as_a_batch
    )

    # Same occurred_at; Wednesday's event ID sorts first, so the retry handles it first.
    await chain.publish(chain.event(WED, ids, n=100), chain.event(TUE, ids, is_latest=False, n=101))

    assert (await chain.labels())[ids[0].value] == ("overpriced", WED, "overpriced")
    assert len(await chain.notifications()) == 1


async def test_a_label_returning_after_a_no_score_day_is_announced_against_the_last_one(
    chain: ChainUnderTest,
) -> None:
    ids = await chain.symbols(2)
    returning = ids[0]
    await chain.announced_tuesday(ids)
    closes = await chain.without_prices(returning)

    await chain.publish(chain.event(TUE, ids))  # no score: its board entry is dropped
    assert returning.value not in await chain.labels()
    assert (await chain.announcements())[returning.value] == ("on_price", TUE)

    await chain.restore(closes)
    await chain.wednesday(jump=[returning])
    await chain.publish(chain.event(WED, ids))

    [(_title, message, *_rest)] = await chain.notifications()
    assert ": on price → overpriced (score +" in message
    assert (await chain.announcements())[returning.value] == ("overpriced", WED)


async def test_a_daily_catch_up_runs_the_models_once_per_day_and_lists_every_symbol(
    chain: ChainUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = await chain.symbols(2)
    await chain.publish(chain.event(FRIDAY, ids))
    await chain.wednesday()
    runs: Counter[date] = Counter()
    real = window_valuations.model_runners

    def counting(settings: ValuationSettings) -> dict[ModelId, ModelRunner]:
        def wrap(run: ModelRunner) -> ModelRunner:
            def runner(
                series: PriceSeries, horizon: Horizon, min_points: int, rng: np.random.Generator
            ) -> ModelResult:
                runs[series.last_date] += 1
                return run(series, horizon, min_points, rng)

            return runner

        return {model: wrap(run) for model, run in real(settings).items()}

    monkeypatch.setattr(window_valuations, "model_runners", counting)
    # The daily job publishes each Symbol's PricesUpdated (with its trading day) first.
    priced = [
        PricesUpdated(
            event_id=UUID(int=(14 << 100) | n),
            occurred_at=WEDNESDAY_EVENING - timedelta(minutes=1),
            symbol_id=s.value,
            trading_day=WED,
            last_price_date=WED,
        )
        for n, s in enumerate(ids)
    ]

    await chain.publish(
        *priced,
        chain.event(MON, ids, is_latest=False),
        chain.event(TUE, ids, is_latest=False),
        chain.event(WED, ids),
    )

    assert set(runs) == {MON, TUE, WED}
    assert len(set(runs.values())) == 1  # each day's models ran once, the latest day too
    assert await chain.recalculated() == {FRIDAY: 2, MON: 2, TUE: 2, WED: 2}


async def test_a_symbol_failing_on_the_latest_day_is_not_announced_from_an_older_day(
    chain: ChainUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = await chain.symbols(1)
    async with chain.chain.engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE marketdata.price_daily SET adjusted_close = adjusted_close * 1.2"
                " WHERE day = CAST(:tue AS date) AND symbol_id = :id"
            ),
            {"tue": TUE, "id": ids[0].value},
        )
    await chain.publish(chain.event(FRIDAY, ids))  # announced as of Friday: on price
    await chain.wednesday(jump=ids, close=BROKEN_CLOSE)
    real = window_valuations.model_runners

    def failing_on_the_broken_close(settings: ValuationSettings) -> dict[ModelId, ModelRunner]:
        def wrap(run: ModelRunner) -> ModelRunner:
            def runner(
                series: PriceSeries, horizon: Horizon, min_points: int, rng: np.random.Generator
            ) -> ModelResult:
                if f"{series.last_close:.4f}" == BROKEN_CLOSE:
                    raise RuntimeError("model blew up")
                return run(series, horizon, min_points, rng)

            return runner

        return {model: wrap(run) for model, run in real(settings).items()}

    monkeypatch.setattr(window_valuations, "model_runners", failing_on_the_broken_close)

    await chain.publish(chain.event(TUE, ids, is_latest=False), chain.event(WED, ids))

    assert await chain.notifications() == []
    assert (await chain.announcements())[ids[0].value][1] == FRIDAY
