"""RefreshValuationLabels and its event handlers on real Postgres (command and event seams)."""

from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.marketdata.application.api import PricesUpdated
from app.platform.app_factory import collected_event_publishers
from app.platform.clock import FixedClock
from app.platform.database import create_session_factory
from app.platform.events.dispatcher import Dispatcher
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.settings import Settings
from app.ports.events import HandlerContext, Subscription
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.adapters.inbound.events import build_refresh, subscriptions
from app.valuation.application import window_valuations
from app.valuation.application.api import ValuationSettingsChanged
from app.valuation.application.refresh_valuation_labels import RefreshValuationLabels
from app.valuation.domain.analysis_period import PeriodPreset
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.models import ModelRunner
from app.valuation.domain.valuation_settings import ValuationSettings
from tests.support.n_plus_one import query_budget
from tests.valuation.label_support import add_symbol_with_prices, reset

NOW = datetime(2026, 11, 26, 9, 0, tzinfo=UTC)
LAST = date(2025, 12, 31)


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    await reset(eng)
    yield eng
    await reset(eng)  # other suites assume no stored prices
    await eng.dispose()


class StatementLog:
    """Every statement the engine runs, for counting a refresh's reads and writes."""

    def __init__(self, *engines: AsyncEngine) -> None:
        self.statements: list[str] = []
        for engine in engines:
            event.listen(engine.sync_engine, "before_cursor_execute", self._record)

    def _record(self, _c: Any, _cur: Any, statement: str, *_a: Any) -> None:
        self.statements.append(statement.lower())

    def count(self, fragment: str) -> int:
        return sum(fragment in s for s in self.statements)


def _refresh(app: FastAPI, session: Any) -> RefreshValuationLabels:
    return build_refresh(
        HandlerContext(session, FixedClock(NOW)), app.state.marketdata_api, app.state.compute
    )


async def _board(engine: AsyncEngine) -> dict[UUID, tuple[str, int, str, date]]:
    async with engine.connect() as conn:
        rows = await conn.execute(
            text(
                "SELECT symbol_id, label, score, period, last_price_date FROM valuation.label_board"
            )
        )
        return {r[0]: (r[1], r[2], r[3], r[4]) for r in rows}


async def test_refreshing_five_symbols_loads_prices_once_and_saves_once(
    engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    ids = [await add_symbol_with_prices(engine, n) for n in range(5)]
    log = StatementLog(engine, migrated_app.state.engine)

    async with create_session_factory(engine)() as session, session.begin():
        with query_budget():
            await _refresh(migrated_app, session)(ids)

    assert log.count("from marketdata.price_daily") == 1
    assert log.count("insert into valuation.label_board") == 1
    board = await _board(engine)
    assert set(board) == {s.value for s in ids}
    assert {row[2] for row in board.values()} == {PeriodPreset.ONE_YEAR.value}
    assert {row[3] for row in board.values()} == {LAST}


async def test_a_refresh_publishes_no_event(engine: AsyncEngine, migrated_app: FastAPI) -> None:
    ids = [await add_symbol_with_prices(engine, n) for n in range(2)]

    async with create_session_factory(engine)() as session, session.begin():
        await _refresh(migrated_app, session)(ids)

    async with engine.connect() as conn:
        count = (await conn.execute(text("SELECT count(*) FROM valuation.outbox"))).scalar_one()
    assert count == 0


async def test_a_second_refresh_with_nothing_new_writes_nothing(
    engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    ids = [await add_symbol_with_prices(engine, n) for n in range(2)]
    factory = create_session_factory(engine)
    async with factory() as session, session.begin():
        await _refresh(migrated_app, session)(ids)
    log = StatementLog(engine, migrated_app.state.engine)

    async with factory() as session, session.begin():
        await _refresh(migrated_app, session)(ids)

    assert log.count("insert into valuation.label_board") == 0


async def test_a_symbol_without_prices_gets_no_entry(
    engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    ids = [await add_symbol_with_prices(engine, 0)]
    empty = await add_symbol_with_prices(engine, 1)
    async with engine.begin() as conn:
        await conn.execute(
            text("DELETE FROM marketdata.price_daily WHERE symbol_id = :s"), {"s": empty.value}
        )

    async with create_session_factory(engine)() as session, session.begin():
        await _refresh(migrated_app, session)([*ids, empty])

    assert set(await _board(engine)) == {ids[0].value}


def _dispatcher(app: FastAPI) -> Dispatcher:
    return Dispatcher(
        app.state.session_factory,
        FixedClock(NOW),
        Settings(db_password="test"),
        collected_event_publishers(),
        _subscriptions(app),
    )


def _subscriptions(app: FastAPI) -> list[Subscription[Any]]:
    return subscriptions(
        app.state.marketdata_api,
        failures=lambda: app.state.error_reporter,
        ids=app.state.ids,
        on_commit=lambda: None,
        compute=app.state.compute,
    )


async def _drain(dispatcher: Dispatcher) -> None:
    while (await dispatcher.run_once()).work_done:
        pass


def _prices_updated(symbol: SymbolId, n: int) -> PricesUpdated:
    return PricesUpdated(
        event_id=UUID(int=(7 << 76) | n),
        occurred_at=NOW,
        symbol_id=symbol.value,
        last_price_date=LAST,
    )


async def test_a_prices_updated_event_refreshes_that_symbol_once(
    engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    a, b = [await add_symbol_with_prices(engine, n) for n in range(2)]
    factory = create_session_factory(engine)
    dispatcher = _dispatcher(migrated_app)

    async with factory() as session, session.begin():
        await OutboxEventPublisher(session, "marketdata").publish(_prices_updated(a, 1))
    await _drain(dispatcher)

    assert set(await _board(engine)) == {a.value}

    log = StatementLog(engine, migrated_app.state.engine)
    handler = next(
        s
        for s in _subscriptions(migrated_app)
        if s.handler_name == "valuation.refresh_labels_on_prices_updated"
    )
    async with factory() as session, session.begin():  # a redelivery reaches the handler again
        await handler.handle(_prices_updated(a, 1), HandlerContext(session, FixedClock(NOW)))
    assert log.count("insert into valuation.label_board") == 0
    assert set(await _board(engine)) == {a.value}
    assert b.value not in await _board(engine)


async def test_a_pass_of_prices_updated_events_loads_prices_once_for_each_symbol_once(
    engine: AsyncEngine, migrated_app: FastAPI, monkeypatch: pytest.MonkeyPatch
) -> None:
    a, b = [await add_symbol_with_prices(engine, n) for n in range(2)]
    factory = create_session_factory(engine)
    async with factory() as session, session.begin():
        publisher = OutboxEventPublisher(session, "marketdata")
        for n, symbol in enumerate([a, a, b, a], start=1):  # a priced three times, b once
            await publisher.publish(_prices_updated(symbol, n))
    models_run: list[ModelId] = []
    real = window_valuations.model_runners

    def counting(settings: ValuationSettings) -> dict[ModelId, ModelRunner]:
        def wrap(model: ModelId, run: ModelRunner) -> ModelRunner:
            def counted(*args: Any) -> ModelResult:
                models_run.append(model)
                return run(*args)

            return counted

        return {m: wrap(m, r) for m, r in real(settings).items()}

    monkeypatch.setattr(window_valuations, "model_runners", counting)
    log = StatementLog(engine, migrated_app.state.engine)

    await _drain(_dispatcher(migrated_app))

    assert set(await _board(engine)) == {a.value, b.value}
    assert log.count("from marketdata.price_daily") == 1
    assert len(models_run) == 2 * len(ModelId)  # every model once for each of the two Symbols


async def test_a_settings_change_refreshes_every_added_symbol(
    engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    ids = [await add_symbol_with_prices(engine, n) for n in range(3)]
    factory = create_session_factory(engine)

    async with factory() as session, session.begin():
        await OutboxEventPublisher(session, "valuation").publish(
            ValuationSettingsChanged(
                event_id=UUID(int=(7 << 76) | 2),
                occurred_at=NOW,
                settings_version=1,
                changed=("thresholds",),
            )
        )
    await _drain(_dispatcher(migrated_app))

    assert set(await _board(engine)) == {s.value for s in ids}
    async with engine.connect() as conn:
        types = (
            (await conn.execute(text("SELECT event_type FROM valuation.outbox"))).scalars().all()
        )
    assert "valuation.ValuationLabelChanged" not in types


async def test_a_symbol_priced_before_valuation_subscribed_gets_an_entry_by_catch_up(
    engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    a = await add_symbol_with_prices(engine, 0)
    async with create_session_factory(engine)() as session, session.begin():
        await OutboxEventPublisher(session, "marketdata").publish(_prices_updated(a, 3))
    await _drain(
        Dispatcher(  # no valuation subscriptions: the event is dispatched to nobody
            migrated_app.state.session_factory,
            FixedClock(NOW),
            Settings(db_password="test"),
            collected_event_publishers(),
            [],
        )
    )
    assert await _board(engine) == {}

    await _drain(_dispatcher(migrated_app))

    assert set(await _board(engine)) == {a.value}


async def test_a_daily_priced_symbol_without_a_board_entry_still_gets_one(
    engine: AsyncEngine, migrated_app: FastAPI
) -> None:
    a = await add_symbol_with_prices(engine, 0)
    async with create_session_factory(engine)() as session, session.begin():
        await OutboxEventPublisher(session, "marketdata").publish(
            _prices_updated(a, 4).model_copy(update={"trading_day": LAST})
        )

    await _drain(_dispatcher(migrated_app))  # no DailyPricesUpdated in the pass

    assert set(await _board(engine)) == {a.value}
