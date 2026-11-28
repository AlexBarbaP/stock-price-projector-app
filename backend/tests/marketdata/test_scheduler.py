"""The marketdata scheduler on real Postgres with a fake provider (inbound scheduler seam)."""

import asyncio
from collections.abc import AsyncGenerator, AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, time
from decimal import Decimal
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine

from app.marketdata.adapters.inbound.events import subscriptions
from app.marketdata.adapters.outbound.settings import SqlMarketDataSettingsRepository
from app.marketdata.adapters.outbound.symbols import SqlSymbolRepository
from app.marketdata.application.api import SymbolAdded
from app.marketdata.domain.price import PriceBar
from app.marketdata.domain.symbol import BackfillState, Symbol
from app.platform.app_factory import create_app
from app.platform.clock import FixedClock
from app.platform.settings import Settings
from app.ports.events import HandlerContext
from app.shared_kernel.isin import ISIN
from app.shared_kernel.symbol_id import SymbolId
from tests.conftest import OWNER_IDENTIFIER, OWNER_PASSWORD
from tests.marketdata.fakes import EUR, FAKE_ISIN, FakeMarketDataProvider, listing
from tests.support.events import clear_event_tables

# Wednesday 2026-11-25, 21:00 in Amsterdam: Monday to Wednesday are owed.
AT = datetime(2026, 11, 25, 20, 0, tzinfo=UTC)
HISTORY = [PriceBar(date(2026, 11, d), Decimal("41.5000")) for d in (20, 23, 24, 25)]
TIMEOUT = 5.0


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    async with eng.begin() as conn:
        await conn.execute(
            text(
                "TRUNCATE identity.account, identity.session, marketdata.symbol,"
                " marketdata.price_daily,"
                " marketdata.quoted_fill_attempt, marketdata.job_run, marketdata.outbox,"
                " marketdata.outbox_delivery, marketdata.inbox, notifications.notification"
            )
        )
    yield eng
    await clear_event_tables(eng)
    await eng.dispose()


def _app(migrated_url: str, provider: FakeMarketDataProvider | None) -> FastAPI:
    return create_app(
        Settings(
            db_password="test",
            database_url=migrated_url,
            events_dispatcher_enabled=False,
            marketdata_scheduler_enabled=True,
        ),
        FixedClock(AT),
        market_data_provider=provider,
    )


@asynccontextmanager
async def _running(app: FastAPI) -> AsyncGenerator[None]:
    async with app.router.lifespan_context(app):
        yield


def _symbol(n: int, state: BackfillState = BackfillState.PENDING) -> Symbol:
    return Symbol(
        SymbolId(UUID(int=n)), ISIN(FAKE_ISIN), "XETR", f"FAKE{n}.DE", f"Fund {n}", EUR,
        backfill_state=state,
    )  # fmt: skip


async def _store(engine: AsyncEngine, *symbols: Symbol) -> None:
    async with async_sessionmaker(engine)() as session, session.begin():
        for symbol in symbols:
            await SqlSymbolRepository(session).add(symbol)


async def _state(engine: AsyncEngine, n: int) -> str:
    async with engine.connect() as conn:
        row = await conn.execute(
            text("SELECT backfill_state FROM marketdata.symbol WHERE id = :id"), {"id": UUID(int=n)}
        )
        return str(row.scalar_one())


async def _until(condition: Callable[[], Awaitable[bool]]) -> None:
    async with asyncio.timeout(TIMEOUT):
        while not await condition():
            await asyncio.sleep(0.02)


async def test_startup_resumes_unfinished_backfills_and_runs_the_catch_up(
    migrated_url: str, engine: AsyncEngine
):
    await _store(
        engine,
        _symbol(1, BackfillState.PENDING),
        _symbol(2, BackfillState.BACKFILLING),
        _symbol(3, BackfillState.FAILED),
    )
    app = _app(migrated_url, FakeMarketDataProvider(history=HISTORY))

    async with _running(app):

        async def runs() -> int:
            async with engine.connect() as conn:
                row = await conn.execute(text("SELECT count(*) FROM marketdata.job_run"))
                return int(row.scalar_one())

        async def done() -> bool:
            states = [await _state(engine, n) for n in (1, 2, 3)]
            return states == ["complete"] * 3 and await runs() == 1

        await _until(done)  # no earlier success: only the latest due day is owed


async def test_startup_fills_the_quoted_closes_of_a_symbol_stored_with_only_adjusted_closes(
    migrated_url: str, engine: AsyncEngine
):
    await _store(engine, _symbol(1, BackfillState.COMPLETE))
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO marketdata.price_daily (symbol_id, day, adjusted_close)"
                " VALUES (:id, :day, 40.0000)"
            ),
            {"id": UUID(int=1), "day": date(2026, 11, 20)},
        )
    history = [PriceBar(b.day, b.adjusted_close, Decimal("42.0000")) for b in HISTORY]
    app = _app(migrated_url, FakeMarketDataProvider(history=history))

    async with _running(app):

        async def filled() -> bool:
            async with engine.connect() as conn:
                row = await conn.execute(
                    text("SELECT count(*) FROM marketdata.price_daily WHERE quoted_close IS NULL")
                )
                return int(row.scalar_one()) == 0 and await _startup_run_done(engine)

        await _until(filled)


async def test_a_queued_backfill_runs_and_a_failing_one_is_reported_while_the_scheduler_lives(
    migrated_url: str, engine: AsyncEngine
):
    class _FlakyProvider(FakeMarketDataProvider):
        armed = False

        async def daily_history(self, ticker: str, from_day: date) -> list[PriceBar]:
            if self.armed and ticker == "FAKE1.DE":
                raise RuntimeError("balance 1234.50")
            return await super().daily_history(ticker, from_day)

    await _store(engine, _symbol(1, BackfillState.COMPLETE), _symbol(2, BackfillState.COMPLETE))
    provider = _FlakyProvider(history=HISTORY)
    app = _app(migrated_url, provider)
    scheduler = app.state.market_data_scheduler

    async with _running(app):
        await _until(lambda: _startup_run_done(engine))
        provider.armed = True
        # A complete Symbol is never backfilled again: put both back to pending first.
        async with engine.begin() as conn:
            await conn.execute(text("UPDATE marketdata.symbol SET backfill_state = 'pending'"))
        scheduler.queue_backfill(UUID(int=1))
        await _until(lambda: _reported(engine))
        assert scheduler.running

        scheduler.queue_backfill(UUID(int=2))

        async def second_done() -> bool:
            return await _state(engine, 2) == "complete"

        await _until(second_done)


async def _startup_run_done(engine: AsyncEngine) -> bool:
    async with engine.connect() as conn:
        row = await conn.execute(text("SELECT count(*) FROM marketdata.job_run"))
        return int(row.scalar_one()) >= 1


async def _reported(engine: AsyncEngine) -> bool:
    async with engine.connect() as conn:
        row = await conn.execute(
            text(
                "SELECT count(*) FROM notifications.notification"
                " WHERE kind = 'unexpected_error' AND message LIKE '%marketdata.backfill%'"
            )
        )
        return int(row.scalar_one()) >= 1


async def test_adding_a_symbol_queues_its_backfill_after_it_commits(
    migrated_url: str, engine: AsyncEngine
):
    provider = FakeMarketDataProvider(listing(), history=HISTORY)
    app = _app(migrated_url, provider)
    credentials = {"identifier": OWNER_IDENTIFIER, "password": OWNER_PASSWORD}

    async with (
        _running(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client,
    ):
        await client.post("/api/v1/auth/register", json=credentials)
        await client.post("/api/v1/auth/login", json=credentials)
        added = await client.post(
            "/api/v1/symbols", json={"isin": FAKE_ISIN, "exchange": "XETR", "ticker": "FAKE.DE"}
        )
        assert added.status_code == 201
        symbol_id = UUID(added.json()["id"])
        await app.state.dispatcher.run_once()

        async def complete() -> bool:
            async with engine.connect() as conn:
                row = await conn.execute(
                    text("SELECT backfill_state FROM marketdata.symbol WHERE id = :id"),
                    {"id": symbol_id},
                )
                return row.scalar_one() == "complete"

        await _until(complete)


async def test_changing_the_job_time_reschedules_the_daily_job_after_the_commit(
    migrated_url: str, engine: AsyncEngine
):
    app = _app(migrated_url, FakeMarketDataProvider())
    scheduler = app.state.market_data_scheduler
    credentials = {"identifier": OWNER_IDENTIFIER, "password": OWNER_PASSWORD}

    async with (
        _running(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="https://test") as client,
    ):
        await client.post("/api/v1/auth/register", json=credentials)
        await client.post("/api/v1/auth/login", json=credentials)
        assert scheduler.job_time == time(18, 30)

        r = await client.put(
            "/api/v1/settings/market-data",
            json={"min_quote_interval_minutes": 15, "job_time": "07:45"},
        )

        assert r.status_code == 200
        assert scheduler.job_time == time(7, 45)


async def test_the_scheduler_is_off_without_the_setting_and_stops_cleanly_when_on(
    migrated_url: str,
):
    off = create_app(
        Settings(
            db_password="test",
            database_url=migrated_url,
            events_dispatcher_enabled=False,
            marketdata_scheduler_enabled=False,
        )
    )
    async with _running(off):
        assert not off.state.market_data_scheduler.running

    on = _app(migrated_url, FakeMarketDataProvider())
    async with _running(on):
        assert on.state.market_data_scheduler.running
    assert not on.state.market_data_scheduler.running


async def test_a_symbol_added_event_asks_for_a_backfill():
    queued: list[UUID] = []
    [subscription] = subscriptions(queued.append)
    event = SymbolAdded(
        event_id=UUID(int=9),
        occurred_at=AT,
        symbol_id=UUID(int=1),
        isin=FAKE_ISIN,
        exchange="XETR",
        ticker="FAKE.DE",
    )

    await subscription.handle(event, HandlerContext(session=None, clock=FixedClock(AT)))  # pyright: ignore[reportArgumentType]

    assert queued == [UUID(int=1)]


async def test_shutdown_waits_for_a_running_backfill_before_the_engine_goes(
    migrated_url: str, engine: AsyncEngine
):
    entered, release = asyncio.Event(), asyncio.Event()

    async def hold() -> None:
        entered.set()
        await release.wait()

    await _store(engine, _symbol(1, BackfillState.COMPLETE))
    app = _app(migrated_url, FakeMarketDataProvider(history=HISTORY))
    scheduler = app.state.market_data_scheduler

    async with _running(app):
        await _until(lambda: _startup_run_done(engine))
        async with engine.begin() as conn:
            await conn.execute(text("UPDATE marketdata.symbol SET backfill_state = 'pending'"))
        app.state.market_data_provider.set_during_history(hold)
        scheduler.queue_backfill(UUID(int=1))
        async with asyncio.timeout(TIMEOUT):
            await entered.wait()

        stopping = asyncio.create_task(scheduler.stop())
        await asyncio.sleep(0.2)
        assert not stopping.done()  # the job is still running and still needs the engine

        release.set()
        async with asyncio.timeout(TIMEOUT):
            await stopping

        assert await _state(engine, 1) == "complete"
        assert not scheduler.running


async def test_a_settings_update_that_rolls_back_leaves_the_daily_job_where_it_was(
    migrated_url: str, engine: AsyncEngine, monkeypatch: pytest.MonkeyPatch
):
    app = _app(migrated_url, FakeMarketDataProvider())
    scheduler = app.state.market_data_scheduler
    credentials = {"identifier": OWNER_IDENTIFIER, "password": OWNER_PASSWORD}

    async def refuse(*_: object) -> None:
        raise RuntimeError("commit failed")

    async with (
        _running(app),
        AsyncClient(
            transport=ASGITransport(app=app, raise_app_exceptions=False), base_url="https://test"
        ) as client,
    ):
        await client.post("/api/v1/auth/register", json=credentials)
        await client.post("/api/v1/auth/login", json=credentials)
        before = scheduler.job_time
        assert before is not None and before != time(6, 15)
        monkeypatch.setattr(SqlMarketDataSettingsRepository, "save", refuse)

        r = await client.put(
            "/api/v1/settings/market-data",
            json={"min_quote_interval_minutes": 15, "job_time": "06:15"},
        )

        assert r.status_code == 500
        assert scheduler.job_time == before
