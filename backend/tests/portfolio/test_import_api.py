"""POST/GET/DELETE /imports on real Postgres with a fake parser (HTTP seam)."""

from dataclasses import replace
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.portfolio.domain.imports import (
    IgnoredRow,
    ImportFormat,
    ParsedProduct,
    ParseResult,
    RowError,
)
from app.shared_kernel import Currency, Money
from app.shared_kernel.isin import ISIN
from tests.portfolio.conftest import add_tracked_symbol
from tests.portfolio.fakes import FakeParser
from tests.portfolio.import_builders import a_buy

PROBLEM = "application/problem+json"
URL = "/api/v1/imports"
UPLOAD = {"filename": "a.csv", "content": "FAKE-A header\nrow"}

CLEAN = ParseResult(rows=(a_buy(),), ignored=(IgnoredRow(3, "A cash sweep."),), errors=())
BROKEN = ParseResult(rows=(), ignored=(), errors=(RowError(7, "Bad number."),))


@pytest.fixture
async def client(
    portfolio_engine: AsyncEngine, migrated_app: FastAPI, logged_in_client: AsyncClient
) -> AsyncClient:
    async with portfolio_engine.begin() as conn:
        await conn.execute(text("TRUNCATE portfolio.import"))
    await add_tracked_symbol(portfolio_engine)
    migrated_app.state.statement_parsers = [
        FakeParser(ImportFormat.DEGIRO_TRANSACTIONS, "FAKE-A", CLEAN),
        FakeParser(ImportFormat.IBKR_FLEX, "FAKE-B", BROKEN),
    ]
    return logged_in_client


async def _count(engine: AsyncEngine) -> int:
    async with engine.connect() as conn:
        return (await conn.execute(text("SELECT count(*) FROM portfolio.import"))).scalar_one()


async def test_create_answers_201_with_the_preview(client: AsyncClient):
    r = await client.post(URL, json=UPLOAD)

    assert r.status_code == 201
    body = r.json()
    UUID(body["id"])
    assert body["format"] == "degiro-transactions"
    assert body["counts"] == {
        "rows": 1,
        "new": 1,
        "duplicate": 0,
        "without_product_new": 0,
        "without_product_duplicate": 0,
        "ignored": 1,
        "errors": 0,
        "lines": 2,
    }
    assert body["can_confirm"] is True
    assert body["reasons"] == []
    assert body["blockers"] == []
    assert body["ignored"] == [{"line": 3, "reason": "A cash sweep."}]
    assert body["rows"][0] | {"fingerprint": "x"} == {
        "kind": "buy",
        "trade_date": "2026-11-20",
        "product": {
            "name": "Fake World Fund",
            "isin": "ZZTEST000004",
            "exchange_code": "XET",
            "currency": "EUR",
        },
        "quantity": "3.5",
        "price": "100.1234",
        "amount": "350.43",
        "fees": "1.00",
        "currency": "EUR",
        "fees_currency": "EUR",
        "fingerprint": "x",
        "source": "degiro_import",
        "line": 2,
        "status": "new",
        "imported_on": None,
    }


async def test_get_answers_the_same_preview_after_a_round_trip_through_the_database(
    client: AsyncClient,
):
    created = (await client.post(URL, json=UPLOAD)).json()

    r = await client.get(f"{URL}/{created['id']}")

    assert r.status_code == 200
    assert r.json() == created


async def test_row_errors_block_confirm_and_are_listed(client: AsyncClient):
    r = await client.post(URL, json={"filename": "b.csv", "content": "FAKE-B"})

    assert r.status_code == 201
    body = r.json()
    assert body["errors"] == [{"line": 7, "reason": "Bad number.", "raw": None}]  # past the end
    assert body["can_confirm"] is False
    assert body["reasons"] == [
        "1 row(s) in the file could not be read.",
        "Nothing new to import.",
    ]
    assert body["blockers"] == [
        {
            "step": "preview",
            "reason": "1 row(s) in the file could not be read.",
            "product_key": None,
        },
        {"step": "duplicates", "reason": "Nothing new to import.", "product_key": None},
    ]
    assert body["counts"]["lines"] == 1


async def test_cancel_deletes_the_import(client: AsyncClient, portfolio_engine: AsyncEngine):
    created = (await client.post(URL, json=UPLOAD)).json()

    assert (await client.delete(f"{URL}/{created['id']}")).status_code == 204

    assert await _count(portfolio_engine) == 0
    assert (await client.get(f"{URL}/{created['id']}")).status_code == 404


async def test_an_unrecognised_format_answers_422_and_stores_nothing(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    r = await client.post(URL, json={"filename": "x.csv", "content": "something else"})

    assert r.status_code == 422
    assert r.headers["content-type"].startswith(PROBLEM)
    assert r.json()["type"] == "unrecognised-format"
    assert await _count(portfolio_engine) == 0


async def test_a_body_over_5_mb_answers_413(client: AsyncClient, portfolio_engine: AsyncEngine):
    big = "FAKE-A" + "x" * (5 * 1024 * 1024)

    r = await client.post(URL, json={"filename": "big.csv", "content": big})

    assert r.status_code == 413
    assert r.headers["content-type"].startswith(PROBLEM)
    assert await _count(portfolio_engine) == 0


FIVE_MB = 5 * 1024 * 1024


async def test_a_file_of_exactly_5_mb_is_accepted(client: AsyncClient):
    exact = "FAKE-A" + "x" * (FIVE_MB - len("FAKE-A"))

    r = await client.post(URL, json={"filename": "exact.csv", "content": exact})

    assert r.status_code == 201, r.text


async def test_a_file_one_byte_over_5_mb_answers_413(client: AsyncClient):
    over = "FAKE-A" + "x" * (FIVE_MB - len("FAKE-A") + 1)

    r = await client.post(URL, json={"filename": "over.csv", "content": over})

    assert r.status_code == 413


async def test_a_body_too_large_to_hold_a_5_mb_file_answers_413_before_it_is_parsed(
    client: AsyncClient,
):
    """Not even JSON: answered from the declared length, so the body is never parsed. A 5 MB
    file JSON-escapes to at most 6 bytes a byte (\\u0000), so 32 MB cannot be one."""
    r = await client.post(
        URL, content=b"{" * (32 * 1024 * 1024), headers={"content-type": "application/json"}
    )

    assert r.status_code == 413
    assert r.headers["content-type"].startswith(PROBLEM)


async def test_a_body_without_content_is_a_validation_problem(client: AsyncClient):
    r = await client.post(URL, json={"filename": "a.csv"})

    assert r.status_code == 422


async def test_the_raw_content_is_not_stored(client: AsyncClient, portfolio_engine: AsyncEngine):
    await client.post(URL, json={"filename": "a.csv", "content": "FAKE-A unique-marker-text"})

    async with portfolio_engine.connect() as conn:
        dump = await conn.execute(text("SELECT row_to_json(i)::text FROM portfolio.import i"))
        assert "unique-marker-text" not in dump.scalar_one()


async def _expire(engine: AsyncEngine, import_id: str) -> None:
    async with engine.begin() as conn:
        await conn.execute(
            text(
                "UPDATE portfolio.import SET created_at = now() - interval '25 hours',"
                " expires_at = now() - interval '1 hour'"
                " WHERE id = :id"
            ),
            {"id": UUID(import_id)},
        )


async def test_an_expired_import_answers_410_on_get_and_delete(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    created = (await client.post(URL, json=UPLOAD)).json()
    await _expire(portfolio_engine, created["id"])

    for r in (
        await client.get(f"{URL}/{created['id']}"),
        await client.delete(f"{URL}/{created['id']}"),
    ):
        assert r.status_code == 410
        assert r.headers["content-type"].startswith(PROBLEM)
        assert r.json()["type"] == "import-expired"


async def test_creating_an_import_purges_the_expired_ones(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    old = (await client.post(URL, json=UPLOAD)).json()
    await _expire(portfolio_engine, old["id"])

    await client.post(URL, json=UPLOAD)

    assert await _count(portfolio_engine) == 1


async def test_an_unknown_import_answers_404(client: AsyncClient):
    assert (await client.get(f"{URL}/{uuid4()}")).status_code == 404
    assert (await client.delete(f"{URL}/{uuid4()}")).status_code == 404


async def test_every_endpoint_needs_a_session(migrated_app: FastAPI):
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        assert (await anonymous.post(URL, json=UPLOAD)).status_code == 401
        assert (await anonymous.get(f"{URL}/{uuid4()}")).status_code == 401
        assert (await anonymous.delete(f"{URL}/{uuid4()}")).status_code == 401


async def test_the_preview_labels_the_fees_with_their_own_currency(
    client: AsyncClient, migrated_app: FastAPI
):
    """DEGIRO charges EUR fees on a USD trade: one currency label would mislabel the fees."""
    usd = Currency("USD")
    trade = replace(
        a_buy(),
        product=ParsedProduct("Fake US Fund", ISIN("ZZTEST000004"), "XET", usd),
        price=Money(Decimal("10"), usd),
        amount=Money(Decimal("35"), usd),
    )
    migrated_app.state.statement_parsers = [
        FakeParser(ImportFormat.DEGIRO_TRANSACTIONS, "FAKE-A", ParseResult((trade,), (), ()))
    ]

    row = (await client.post(URL, json=UPLOAD)).json()["rows"][0]

    assert (row["currency"], row["fees_currency"]) == ("USD", "EUR")
