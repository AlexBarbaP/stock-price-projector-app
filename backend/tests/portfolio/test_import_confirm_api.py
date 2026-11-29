"""Duplicates and confirm over HTTP on real Postgres with a fake parser (seam c), N+1 detector on.

Five Symbols, so a per-ledger or per-row query would repeat past the detector's threshold.
"""

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from fastapi import FastAPI, Request
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.platform.clock import FixedClock
from app.platform.database import DbSession
from app.platform.events.outbox import OutboxEventPublisher
from app.platform.ids import Uuid7Generator
from app.platform.symbol_lock import SqlSymbolLock
from app.portfolio.adapters.inbound import imports_http
from app.portfolio.adapters.outbound.imported_references import SqlImportedReferences
from app.portfolio.adapters.outbound.imports import SqlImportRepository
from app.portfolio.adapters.outbound.ledgers import SqlLedgerRepository
from app.portfolio.adapters.outbound.product_mappings import SqlProductMappingRepository
from app.portfolio.adapters.outbound.symbol_catalog import MarketdataSymbolCatalog
from app.portfolio.adapters.outbound.symbol_lookup import MarketdataSymbolLookup
from app.portfolio.application.commands.confirm_import import ConfirmImport
from app.portfolio.application.import_review import ImportReviewer
from app.portfolio.application.product_matcher import ProductMatcher
from app.portfolio.domain.imports import ParsedProduct, ParsedRow, ParseResult, RowError, RowKind
from app.portfolio.domain.ledger import AccountLedger, SymbolLedger
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel import Currency, Money, SymbolId
from app.shared_kernel.isin import ISIN
from tests.portfolio.conftest import add_tracked_symbol
from tests.portfolio.fakes import SwappableParser
from tests.support.n_plus_one import query_budget

URL = "/api/v1/imports"
UPLOAD = {"filename": "a.csv", "content": "FAKE rows"}
ISINS = ["ZZTEST000004", "ZZTEST000012", "ZZTEST000020", "ZZTEST000038", "ZZTEST000046"]
EUR = Currency("EUR")
LINE = 2
DAY = date(2026, 11, 20)


def sid(n: int) -> SymbolId:
    return SymbolId(UUID(f"00000000-0000-7000-8000-{n:012d}"))


def eur(amount: str) -> Money:
    return Money(Decimal(amount), EUR)


def trade(kind: RowKind, isin: str, fp: str, quantity: str = "2", on: date = DAY) -> ParsedRow:
    return ParsedRow(
        kind=kind,
        trade_date=on,
        product=ParsedProduct(f"Fake {isin}", ISIN(isin), "XET", EUR),
        quantity=Decimal(quantity),
        price=eur("10"),
        amount=Money(Decimal(quantity) * 10, EUR),
        fees=eur("1"),
        fingerprint=fp,
        source=TransactionSource.DEGIRO_IMPORT,
        line=LINE,
    )


def account_fee(fp: str) -> ParsedRow:
    return ParsedRow(
        kind=RowKind.FEE,
        trade_date=DAY,
        product=None,
        quantity=None,
        price=None,
        amount=eur("2.50"),
        fees=eur("0"),
        fingerprint=fp,
        source=TransactionSource.DEGIRO_IMPORT,
        line=LINE,
    )


def buys(prefix: str = "fp") -> list[ParsedRow]:
    """Two buys of each of the five Symbols."""
    return [trade(RowKind.BUY, isin, f"{prefix}-{isin}-{n}") for isin in ISINS for n in range(2)]


@pytest.fixture
def parser(migrated_app: FastAPI) -> SwappableParser:
    swappable = SwappableParser()
    migrated_app.state.statement_parsers = [swappable]
    return swappable


@pytest.fixture
async def client(
    portfolio_engine: AsyncEngine, logged_in_client: AsyncClient, parser: SwappableParser
) -> AsyncClient:
    async with portfolio_engine.begin() as conn:
        await conn.execute(text("TRUNCATE portfolio.import"))
    for n, isin in enumerate(ISINS, start=1):
        await add_tracked_symbol(portfolio_engine, sid(n), isin, "XETR")
    return logged_in_client


async def upload(
    client: AsyncClient,
    parser: SwappableParser,
    rows: Sequence[ParsedRow],
    errors: Sequence[RowError] = (),
) -> dict[str, Any]:
    numbered = tuple(replace(row, line=n) for n, row in enumerate(rows, start=2))
    parser.result = ParseResult(numbered, (), tuple(errors))
    r = await client.post(URL, json=UPLOAD)
    assert r.status_code == 201, r.text
    return r.json()


async def scalar(engine: AsyncEngine, sql: str) -> Any:
    async with engine.connect() as conn:
        return (await conn.execute(text(sql))).scalar_one()


async def test_confirm_writes_the_rows_and_holdings_show_them_at_once(
    client: AsyncClient, parser: SwappableParser, portfolio_engine: AsyncEngine
):
    preview = await upload(client, parser, [*buys(), account_fee("fp-fee")])

    r = await client.post(f"{URL}/{preview['id']}/confirm")

    assert r.status_code == 200, r.text
    assert r.json() == {"written": 11, "skipped": 0}
    holdings = (await client.get("/api/v1/holdings")).json()
    assert sorted(row["shares"] for row in holdings["rows"]) == ["4.000000"] * 5
    async with portfolio_engine.connect() as conn:
        stored = (
            await conn.execute(
                text("SELECT source, external_reference, symbol_id FROM portfolio.transaction")
            )
        ).all()
    assert {s.source for s in stored} == {"degiro_import"}
    assert {s.external_reference for s in stored} == {r.fingerprint for r in buys()} | {"fp-fee"}
    assert [s.symbol_id for s in stored if s.external_reference == "fp-fee"] == [None]
    assert (await client.get(f"{URL}/{preview['id']}")).status_code == 404


async def test_confirm_writes_one_transactions_imported_event(
    client: AsyncClient, parser: SwappableParser, portfolio_engine: AsyncEngine
):
    preview = await upload(client, parser, [*buys(), account_fee("fp-fee")])

    await client.post(f"{URL}/{preview['id']}/confirm")

    async with portfolio_engine.connect() as conn:
        (event,) = (
            await conn.execute(text("SELECT event_type, payload FROM portfolio.outbox"))
        ).all()
    assert event.event_type == "portfolio.TransactionsImported"
    payload = event.payload
    assert (payload["import_id"], payload["source"]) == (preview["id"], "degiro_import")
    assert len(payload["transactions"]) == 11
    first = payload["transactions"][0]
    assert set(first) == {"transaction_id", "type", "symbol_id", "trade_date", "quantity"}
    assert (first["type"], first["symbol_id"], first["trade_date"], first["quantity"]) == (
        "buy",
        str(sid(1).value),
        "2026-11-20",
        "2.000000",
    )


async def test_an_overlapping_import_flags_and_skips_the_rows_already_stored(
    client: AsyncClient, parser: SwappableParser, portfolio_engine: AsyncEngine
):
    first = await upload(client, parser, buys())
    await client.post(f"{URL}/{first['id']}/confirm")

    second = await upload(client, parser, [*buys(), *buys("later")])

    assert second["counts"] | {"rows": 0} == {
        "rows": 0,
        "new": 10,
        "duplicate": 10,
        "without_product_new": 0,
        "without_product_duplicate": 0,
        "ignored": 0,
        "errors": 0,
        "lines": 20,
    }
    assert [row["status"] for row in second["rows"]] == ["duplicate"] * 10 + ["new"] * 10
    r = await client.post(f"{URL}/{second['id']}/confirm")
    assert r.json() == {"written": 10, "skipped": 10}
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.transaction") == 20


async def test_each_product_counts_its_transactions_new_and_duplicate_with_its_listing(
    client: AsyncClient, parser: SwappableParser
):
    first = await upload(client, parser, buys())
    await client.post(f"{URL}/{first['id']}/confirm")

    second = await upload(client, parser, [*buys(), *buys("later")])

    product = second["products"][0]
    assert (product["isin"], product["transaction_count"]) == (ISINS[0], 4)
    assert (product["new_count"], product["duplicate_count"]) == (2, 2)
    assert product["listing"] == {
        "symbol_id": str(sid(1).value),
        "ticker": "FAKE01.DE",
        "name": "Fake World Fund",
        "exchange": "XETR",
        "exchange_name": "XETRA",
        "currency": "EUR",
    }
    assert [p["transaction_count"] for p in second["products"]] == [4] * 5


async def test_rows_without_a_product_are_counted_apart_so_the_totals_add_up(
    client: AsyncClient, parser: SwappableParser
):
    first = await upload(client, parser, [account_fee("fp-fee-1")])
    await client.post(f"{URL}/{first['id']}/confirm")

    second = await upload(
        client,
        parser,
        [*buys(), account_fee("fp-fee-1"), account_fee("fp-fee-2"), account_fee("fp-fee-3")],
    )

    counts = second["counts"]
    assert (counts["new"], counts["duplicate"]) == (12, 1)
    assert (counts["without_product_new"], counts["without_product_duplicate"]) == (2, 1)
    assert sum(p["new_count"] for p in second["products"]) + counts["without_product_new"] == 12
    assert (
        sum(p["duplicate_count"] for p in second["products"]) + counts["without_product_duplicate"]
        == 1
    )


async def test_a_product_with_no_symbol_has_no_listing(
    client: AsyncClient, parser: SwappableParser
):
    preview = await upload(client, parser, [trade(RowKind.BUY, "ZZTEST000053", "fp-x")])

    [product] = preview["products"]
    assert (product["state"], product["listing"]) == ("missing", None)
    assert (product["transaction_count"], product["new_count"]) == (1, 1)


async def test_a_duplicate_carries_the_amsterdam_date_its_transaction_was_imported_on(
    client: AsyncClient, parser: SwappableParser, migrated_app: FastAPI
):
    # 23:30 UTC on 24 November is 25 November in Amsterdam.
    migrated_app.state.clock = FixedClock(datetime(2026, 11, 24, 23, 30, tzinfo=UTC))
    first = await upload(client, parser, buys()[:1])
    await client.post(f"{URL}/{first['id']}/confirm")
    migrated_app.state.clock = FixedClock(datetime(2026, 11, 27, 9, 0, tzinfo=UTC))

    second = await upload(client, parser, [*buys()[:2], buys()[1]])

    assert [(r["status"], r["imported_on"]) for r in second["rows"]] == [
        ("duplicate", "2026-11-25"),
        ("new", None),
        ("duplicate", None),  # repeats a row of this file, not an imported one
    ]


async def test_a_duplicate_recorded_before_import_dates_were_kept_has_none(
    client: AsyncClient, parser: SwappableParser, portfolio_engine: AsyncEngine
):
    first = await upload(client, parser, buys()[:1])
    await client.post(f"{URL}/{first['id']}/confirm")
    async with portfolio_engine.begin() as conn:
        await conn.execute(text("UPDATE portfolio.transaction SET recorded_at = NULL"))

    second = await upload(client, parser, buys()[:1])

    assert [(r["status"], r["imported_on"]) for r in second["rows"]] == [("duplicate", None)]


async def test_the_same_file_twice_adds_nothing_the_second_time(
    client: AsyncClient, parser: SwappableParser, portfolio_engine: AsyncEngine
):
    for _ in range(2):
        preview = await upload(client, parser, buys())
        await client.post(f"{URL}/{preview['id']}/confirm")

    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.transaction") == 10
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.outbox") == 1


async def test_an_import_with_nothing_new_cannot_be_confirmed(
    client: AsyncClient, parser: SwappableParser, portfolio_engine: AsyncEngine
):
    first = await upload(client, parser, buys())
    await client.post(f"{URL}/{first['id']}/confirm")

    again = await upload(client, parser, buys())

    assert again["counts"]["new"] == 0
    assert again["can_confirm"] is False
    assert again["reasons"] == ["Nothing new to import."]
    assert again["blockers"] == [
        {"step": "duplicates", "reason": "Nothing new to import.", "product_key": None}
    ]
    r = await client.post(f"{URL}/{again['id']}/confirm")
    assert r.status_code == 409, r.text
    assert r.json()["type"] == "import-not-confirmable"
    assert r.json()["reasons"] == ["Nothing new to import."]
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.outbox") == 1
    assert (await client.get(f"{URL}/{again['id']}")).status_code == 200


async def test_confirm_is_refused_with_the_reasons_while_rows_are_unreadable(
    client: AsyncClient, parser: SwappableParser, portfolio_engine: AsyncEngine
):
    preview = await upload(client, parser, buys(), errors=[RowError(4, "Bad number.")])

    r = await client.post(f"{URL}/{preview['id']}/confirm")

    assert r.status_code == 409
    body = r.json()
    assert body["type"] == "import-not-confirmable"
    assert body["reasons"] == preview["reasons"]
    assert body["rows"] == []
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.transaction") == 0


async def test_a_sell_below_zero_refuses_the_whole_confirm_naming_the_row(
    client: AsyncClient, parser: SwappableParser, portfolio_engine: AsyncEngine
):
    rows = [*buys(), trade(RowKind.SELL, ISINS[2], "fp-sell", quantity="9")]
    preview = await upload(client, parser, rows)

    r = await client.post(f"{URL}/{preview['id']}/confirm")

    assert r.status_code == 409
    assert r.json()["rows"] == [11]
    assert "Line 12" in r.json()["reasons"][0]
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.transaction") == 0
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.outbox") == 0
    assert (await client.get(f"{URL}/{preview['id']}")).status_code == 200


async def test_confirming_an_unknown_import_answers_404(client: AsyncClient):
    assert (await client.post(f"{URL}/{UUID(int=5)}/confirm")).status_code == 404


async def test_confirm_needs_a_session(migrated_app: FastAPI):
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        assert (await anonymous.post(f"{URL}/{UUID(int=5)}/confirm")).status_code == 401


class FaultAfterDelete(SqlImportRepository):
    """The real repository, failing right after it has deleted the import: the last step."""

    async def delete(self, import_id: UUID) -> None:
        await super().delete(import_id)
        raise RuntimeError("injected fault")


class FaultAfterWrite(SqlLedgerRepository):
    """The real repository, failing right after it has written the ledgers."""

    async def save_all(self, ledgers: Sequence[SymbolLedger | AccountLedger]) -> None:
        await super().save_all(ledgers)
        raise RuntimeError("injected fault")


async def test_a_fault_after_rows_are_written_rolls_everything_back(
    client: AsyncClient,
    parser: SwappableParser,
    migrated_app: FastAPI,
    portfolio_engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
):
    preview = await upload(client, parser, buys())
    state = migrated_app.state

    with query_budget(), pytest.raises(RuntimeError, match="injected fault"):
        async with sessions() as session, session.begin():
            reviewer = ImportReviewer(
                ProductMatcher(
                    [parser],
                    MarketdataSymbolLookup(state.marketdata_api),
                    SqlProductMappingRepository(session),
                ),
                SqlImportedReferences(session),
            )
            confirm = ConfirmImport(
                SqlImportRepository(session),
                reviewer,
                FaultAfterWrite(session, state.clock),
                MarketdataSymbolCatalog(state.marketdata_api),
                OutboxEventPublisher(session, "portfolio", lambda: None),
                FixedClock(state.clock.now()),
                Uuid7Generator(),
                SqlSymbolLock(session),
            )
            await confirm(UUID(preview["id"]))

    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.transaction") == 0
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.ledger") == 0
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.outbox") == 0
    assert (await client.get(f"{URL}/{preview['id']}")).status_code == 200


async def test_a_fault_after_the_event_and_the_import_delete_rolls_everything_back(
    client: AsyncClient,
    parser: SwappableParser,
    migrated_app: FastAPI,
    portfolio_engine: AsyncEngine,
    sessions: async_sessionmaker[AsyncSession],
):
    preview = await upload(client, parser, buys())
    state = migrated_app.state

    with pytest.raises(RuntimeError, match="injected fault"):
        async with sessions() as session, session.begin():
            reviewer = ImportReviewer(
                ProductMatcher(
                    [parser],
                    MarketdataSymbolLookup(state.marketdata_api),
                    SqlProductMappingRepository(session),
                ),
                SqlImportedReferences(session),
            )
            confirm = ConfirmImport(
                FaultAfterDelete(session),
                reviewer,
                SqlLedgerRepository(session, state.clock),
                MarketdataSymbolCatalog(state.marketdata_api),
                OutboxEventPublisher(session, "portfolio", lambda: None),
                FixedClock(state.clock.now()),
                Uuid7Generator(),
                SqlSymbolLock(session),
            )
            await confirm(UUID(preview["id"]))

    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.transaction") == 0
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.ledger") == 0
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.outbox") == 0
    assert (await client.get(f"{URL}/{preview['id']}")).status_code == 200


class StaleReferences(SqlImportedReferences):
    """A review that saw no stored rows: another confirm committed them after it looked."""

    async def existing(
        self, references: Sequence[tuple[TransactionSource, str]]
    ) -> Mapping[tuple[TransactionSource, str], datetime | None]:
        return {}


async def test_a_racing_duplicate_answers_409_and_writes_nothing_more(
    client: AsyncClient,
    parser: SwappableParser,
    migrated_app: FastAPI,
    portfolio_engine: AsyncEngine,
):
    rows = buys()
    first = await upload(client, parser, rows)
    second = await upload(client, parser, rows)  # previews as all new: nothing stored yet
    assert (await client.post(f"{URL}/{first['id']}/confirm")).status_code == 200

    def racing_confirm(request: Request, session: DbSession) -> ConfirmImport:
        state = request.app.state
        reviewer = ImportReviewer(
            ProductMatcher(
                [parser],
                MarketdataSymbolLookup(state.marketdata_api),
                SqlProductMappingRepository(session),
            ),
            StaleReferences(session),
        )
        return ConfirmImport(
            SqlImportRepository(session),
            reviewer,
            SqlLedgerRepository(session, state.clock),
            MarketdataSymbolCatalog(state.marketdata_api),
            OutboxEventPublisher(session, "portfolio", state.dispatcher.wake),
            state.clock,
            state.ids,
            SqlSymbolLock(session),
        )

    migrated_app.dependency_overrides[imports_http._confirm] = racing_confirm  # pyright: ignore[reportPrivateUsage]
    try:
        r = await client.post(f"{URL}/{second['id']}/confirm")
    finally:
        migrated_app.dependency_overrides.pop(imports_http._confirm)  # pyright: ignore[reportPrivateUsage]

    assert r.status_code == 409, r.text
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.transaction") == 10
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.outbox") == 1
    assert (await client.get(f"{URL}/{second['id']}")).status_code == 200


async def test_confirm_writes_more_rows_than_one_insert_statement_can_bind(
    client: AsyncClient, parser: SwappableParser, portfolio_engine: AsyncEngine
):
    """11 bind parameters a Transaction: a one-statement VALUES insert breaks above 2,978 rows."""
    many = [trade(RowKind.BUY, ISINS[0], f"fp-{n}", quantity="1") for n in range(3_000)]
    preview = await upload(client, parser, [*many, account_fee("fp-fee")])

    r = await client.post(f"{URL}/{preview['id']}/confirm")

    assert r.status_code == 200, r.text
    assert r.json() == {"written": 3_001, "skipped": 0}
    assert await scalar(portfolio_engine, "SELECT count(*) FROM portfolio.transaction") == 3_001
