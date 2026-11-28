"""The search query is on the query side: its scope reaches the reader and nothing else."""

import dataclasses
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from app.marketdata.application.ports.outbound.symbol_read_units import SymbolReadScope
from app.marketdata.application.queries.search_symbols import SearchSymbols
from tests.marketdata.fakes import (
    FakeMarketDataProvider,
    InMemorySymbolReader,
    InMemorySymbols,
    listing,
)


def test_the_read_scope_holds_the_reader_only():
    assert [f.name for f in dataclasses.fields(SymbolReadScope)] == ["reader"]


class _ReaderOnlyUnits:
    @asynccontextmanager
    async def begin(self) -> AsyncGenerator[SymbolReadScope]:
        yield SymbolReadScope(InMemorySymbolReader(InMemorySymbols()))


async def test_search_runs_on_a_scope_without_repository_or_publisher():
    results = await SearchSymbols(FakeMarketDataProvider(listing()), _ReaderOnlyUnits())("fake")

    assert [r.can_add for r in results] == [True]
