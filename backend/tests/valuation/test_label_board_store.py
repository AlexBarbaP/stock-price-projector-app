"""The label board repository on real Postgres: what one session reads back after it saved.

The dispatcher runs every valuation handler of a pass in one session, so a board read must see
what an earlier handler of the pass stored, whatever that session has loaded already.
"""

from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from app.platform.database import create_session_factory
from app.valuation.adapters.outbound.label_board_store import (
    SqlLabelBoardReader,
    SqlLabelBoardRepository,
)
from app.valuation.adapters.outbound.tables import LabelBoardRow
from app.valuation.domain.analysis_period import PeriodPreset
from app.valuation.domain.label_announcement import AnnouncedLabel
from app.valuation.domain.label_board import LabelEntry, ValuationLabelBoard
from app.valuation.domain.valuation import ValuationLabel
from tests.valuation.label_support import reset, symbol

FUND = symbol(1)
TUE, WED = date(2026, 11, 24), date(2026, 11, 25)
ON, OVER = ValuationLabel.ON_PRICE, ValuationLabel.OVERPRICED


def entry(label: ValuationLabel, day: date) -> LabelEntry:
    return LabelEntry(FUND, label, 0, PeriodPreset.ONE_YEAR, day)


@pytest.fixture
async def engine(migrated_url: str) -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(migrated_url)
    await reset(eng)
    yield eng
    await reset(eng)
    await eng.dispose()


async def test_a_board_read_after_a_save_in_the_same_session_sees_the_saved_board(
    engine: AsyncEngine,
) -> None:
    factory = create_session_factory(engine)
    async with factory() as session, session.begin():
        board = ValuationLabelBoard()
        board.record_day(TUE, {FUND: entry(ON, TUE)})
        board.announce([FUND])
        await SqlLabelBoardRepository(session).save(board)

    async with factory() as session, session.begin():
        repository = SqlLabelBoardRepository(session)
        # Rows an earlier handler of the pass loaded and still holds.
        loaded: list[Any] = list((await session.execute(select(LabelBoardRow))).scalars())
        board = await repository.get()
        board.record_day(WED, {FUND: entry(OVER, WED)})
        board.announce([FUND])
        await repository.save(board)

        again = await repository.get()

        assert loaded
        assert again.entries[FUND] == entry(OVER, WED)
        assert again.announced[FUND] == AnnouncedLabel(OVER, WED)


async def test_a_dropped_entry_keeps_its_announced_label_once_saved(engine: AsyncEngine) -> None:
    factory = create_session_factory(engine)
    async with factory() as session, session.begin():
        board = ValuationLabelBoard()
        board.record_day(TUE, {FUND: entry(ON, TUE)})
        board.announce([FUND])
        await SqlLabelBoardRepository(session).save(board)

    async with factory() as session, session.begin():
        repository = SqlLabelBoardRepository(session)
        board = await repository.get()
        board.record_day(WED, {FUND: None})
        await repository.save(board)

    async with factory() as session:
        again = await SqlLabelBoardRepository(session).get()

    assert again.entries == {}
    assert again.announced == {FUND: AnnouncedLabel(ON, TUE)}


async def test_a_label_read_after_a_save_in_the_same_session_sees_the_saved_label(
    engine: AsyncEngine,
) -> None:
    factory = create_session_factory(engine)
    async with factory() as session, session.begin():
        board = ValuationLabelBoard()
        board.record_day(TUE, {FUND: entry(ON, TUE)})
        await SqlLabelBoardRepository(session).save(board)

    async with factory() as session, session.begin():
        reader = SqlLabelBoardReader(session)
        # Rows an earlier handler of the pass loaded and still holds.
        loaded: list[Any] = list((await session.execute(select(LabelBoardRow))).scalars())
        [before] = await reader.read([FUND], after=None, limit=None)
        repository = SqlLabelBoardRepository(session)
        board = await repository.get()
        board.record_day(WED, {FUND: entry(OVER, WED)})
        await repository.save(board)

        [after] = await reader.read([FUND], after=None, limit=None)

    assert loaded
    assert (before.label, after.label) == (ON, OVER)
    assert after.last_price_date == WED
