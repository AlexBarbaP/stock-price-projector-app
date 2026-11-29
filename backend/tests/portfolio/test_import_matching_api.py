"""Product matching over HTTP on real Postgres with a fake parser (seam c), N+1 detector on."""

from typing import Any
from urllib.parse import quote
from uuid import UUID

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.portfolio.domain.imports import ImportFormat, ParseResult
from tests.portfolio.conftest import add_tracked_symbol
from tests.portfolio.fakes import FakeParser
from tests.portfolio.import_builders import row, sid

URL = "/api/v1/imports"
UPLOAD = {"filename": "a.csv", "content": "FAKE rows"}
ISINS = ["ZZTEST000004", "ZZTEST000012", "ZZTEST000020", "ZZTEST000038", "ZZTEST000046"]
USD_ISIN = "ZZTEST000053"
AMBIGUOUS_ISIN = "ZZTEST000061"
MISSING_ISIN = "ZZTEST000079"


@pytest.fixture
async def client(
    portfolio_engine: AsyncEngine, migrated_app: FastAPI, logged_in_client: AsyncClient
) -> AsyncClient:
    async with portfolio_engine.begin() as conn:
        await conn.execute(text("TRUNCATE portfolio.import"))
    for n, isin in enumerate(ISINS, start=1):
        await add_tracked_symbol(portfolio_engine, sid(n), isin, "XETR")
    await add_tracked_symbol(portfolio_engine, sid(20), AMBIGUOUS_ISIN, "XAMS")
    await add_tracked_symbol(portfolio_engine, sid(21), AMBIGUOUS_ISIN, "XPAR")
    rows = [row(isin, fp=isin) for isin in ISINS]
    rows += [row(USD_ISIN, currency="USD"), row(AMBIGUOUS_ISIN), row(MISSING_ISIN)]
    migrated_app.state.statement_parsers = [
        FakeParser(ImportFormat.DEGIRO_TRANSACTIONS, "FAKE", ParseResult(tuple(rows), (), ()))
    ]
    return logged_in_client


def by_key(body: dict[str, Any], isin: str) -> dict[str, Any]:
    return next(p for p in body["products"] if p["isin"] == isin)


async def test_the_preview_lists_every_product_with_its_match_state(client: AsyncClient):
    r = await client.post(URL, json=UPLOAD)

    assert r.status_code == 201
    body = r.json()
    assert len(body["products"]) == 8
    matched = by_key(body, ISINS[0])
    assert matched["state"] == "matched"
    assert matched["symbol_id"] == str(sid(1).value)
    assert matched["key"] == f"{ISINS[0]}:XET"
    assert by_key(body, USD_ISIN)["state"] == "non-eur"
    ambiguous = by_key(body, AMBIGUOUS_ISIN)
    assert ambiguous["state"] == "ambiguous"
    assert {c["symbol_id"] for c in ambiguous["candidates"]} == {
        str(sid(20).value),
        str(sid(21).value),
    }
    venues = {(c["exchange"], c["exchange_name"], c["currency"]) for c in ambiguous["candidates"]}
    assert venues == {
        ("XAMS", "Euronext Amsterdam", "EUR"),
        ("XPAR", "Euronext Paris", "EUR"),
    }
    assert by_key(body, MISSING_ISIN)["state"] == "missing"
    assert body["can_confirm"] is False
    assert len(body["reasons"]) == 3


async def test_put_sets_a_match_remembers_it_and_a_new_import_reuses_it(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    created: dict[str, Any] = (await client.post(URL, json=UPLOAD)).json()
    key = by_key(created, AMBIGUOUS_ISIN)["key"]

    r = await client.put(
        f"{URL}/{created['id']}/products/{key}", json={"symbol_id": str(sid(21).value)}
    )

    assert r.status_code == 200
    assert by_key(r.json(), AMBIGUOUS_ISIN)["state"] == "matched"
    assert by_key(r.json(), AMBIGUOUS_ISIN)["symbol_id"] == str(sid(21).value)
    async with portfolio_engine.connect() as conn:
        saved = (
            await conn.execute(text("SELECT count(*) FROM portfolio.product_mapping"))
        ).scalar_one()
    assert saved == 1
    again = (await client.post(URL, json=UPLOAD)).json()
    assert by_key(again, AMBIGUOUS_ISIN)["symbol_id"] == str(sid(21).value)


async def test_put_refuses_a_symbol_with_another_isin(client: AsyncClient):
    created: dict[str, Any] = (await client.post(URL, json=UPLOAD)).json()
    key = by_key(created, AMBIGUOUS_ISIN)["key"]

    r = await client.put(
        f"{URL}/{created['id']}/products/{key}", json={"symbol_id": str(sid(1).value)}
    )

    assert r.status_code == 422
    assert r.json()["type"] == "product-match-refused"


async def test_put_refuses_an_untracked_symbol(client: AsyncClient):
    created: dict[str, Any] = (await client.post(URL, json=UPLOAD)).json()
    key = by_key(created, AMBIGUOUS_ISIN)["key"]

    r = await client.put(
        f"{URL}/{created['id']}/products/{key}", json={"symbol_id": str(sid(99).value)}
    )

    assert r.status_code == 422
    assert r.json()["type"] == "symbol-not-tracked"


async def test_put_refuses_a_non_eur_product(client: AsyncClient):
    created: dict[str, Any] = (await client.post(URL, json=UPLOAD)).json()
    key = by_key(created, USD_ISIN)["key"]

    r = await client.put(
        f"{URL}/{created['id']}/products/{key}", json={"symbol_id": str(sid(1).value)}
    )

    assert r.status_code == 422
    assert "USD" in r.json()["detail"]


async def test_put_on_an_unknown_product_or_import_answers_404(client: AsyncClient):
    created: dict[str, Any] = (await client.post(URL, json=UPLOAD)).json()
    body = {"symbol_id": str(sid(1).value)}

    assert (
        await client.put(f"{URL}/{created['id']}/products/nope:XET", json=body)
    ).status_code == 404
    assert (await client.put(f"{URL}/{UUID(int=5)}/products/x:y", json=body)).status_code == 404


async def test_put_needs_a_session(migrated_app: FastAPI):
    async with AsyncClient(
        transport=ASGITransport(app=migrated_app), base_url="https://test"
    ) as anonymous:
        r = await anonymous.put(
            f"{URL}/{UUID(int=5)}/products/x:y", json={"symbol_id": str(sid(1).value)}
        )
        assert r.status_code == 401


@pytest.mark.parametrize("code", ["XA/B", "", "%2F?#"], ids=["slash", "empty", "reserved"])
async def test_put_finds_a_product_whose_exchange_code_needs_escaping_in_the_url(
    client: AsyncClient, migrated_app: FastAPI, code: str
):
    rows = (row(AMBIGUOUS_ISIN, code=code),)
    migrated_app.state.statement_parsers = [
        FakeParser(ImportFormat.DEGIRO_TRANSACTIONS, "FAKE", ParseResult(rows, (), ()))
    ]
    created: dict[str, Any] = (await client.post(URL, json=UPLOAD)).json()
    key = by_key(created, AMBIGUOUS_ISIN)["key"]

    r = await client.put(
        f"{URL}/{created['id']}/products/{quote(key, safe='')}",
        json={"symbol_id": str(sid(21).value)},
    )

    assert r.status_code == 200, r.text
    assert by_key(r.json(), AMBIGUOUS_ISIN)["symbol_id"] == str(sid(21).value)


async def test_the_preview_counts_products_by_match_state_and_names_each_blocker_once(
    client: AsyncClient,
):
    body = (await client.post(URL, json=UPLOAD)).json()

    assert body["match_counts"] == {
        "total": 8,
        "matched": 5,
        "ambiguous": 1,
        "missing": 1,
        "non_eur": 1,
        "unresolved": 3,
    }
    blockers = body["blockers"]
    assert [b["step"] for b in blockers] == ["match"] * 3
    assert {b["product_key"] for b in blockers} == {
        by_key(body, isin)["key"] for isin in (USD_ISIN, AMBIGUOUS_ISIN, MISSING_ISIN)
    }
    assert [b["reason"] for b in blockers] == body["reasons"]
