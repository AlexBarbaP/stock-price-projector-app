"""Each anonymised broker sample through the real parsers and the backend (spec 05, ticket 09).

Upload, match, confirm, then `GET /holdings`. Every expected number is typed by hand from the
sample file (summed from its rows), never taken from parser output. N+1 detector on: the DEGIRO
Transactions sample is the largest (54 rows, five Symbols). The Account sample is in Spanish: its
eight market connectivity fees are the only rows imported (USD dividends are ignored rows).
"""

from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.shared_kernel import SymbolId
from tests.portfolio.conftest import add_tracked_symbol

URL = "/api/v1/imports"
SAMPLES = Path(__file__).parent / "fixtures" / "broker_exports"
DEGIRO_TRANSACTIONS = SAMPLES / "degiro" / "transactions" / "degiro-transactions.csv"
DEGIRO_ACCOUNT = SAMPLES / "degiro" / "account" / "degiro-account.csv"
IBKR_FLEX_1 = SAMPLES / "ibkr" / "flex" / "ibkr-flex_1.csv"
IBKR_FLEX_2 = SAMPLES / "ibkr" / "flex" / "ibkr-flex_2.csv"

IT_SECTOR = "IE00B3WJKG14"
ALL_WORLD = "IE00BK5BQT80"
CORE_SP500 = "IE00B5BMR087"
CORE_WORLD = "IE00B4L5Y983"
HIGH_DIV = "IE00BWTN6Y99"
LISTINGS = [
    (IT_SECTOR, "XETR"),
    (ALL_WORLD, "XETR"),
    (CORE_SP500, "XETR"),
    (CORE_WORLD, "XAMS"),
    (HIGH_DIV, "XETR"),
]


@pytest.fixture
async def client(portfolio_engine: AsyncEngine, logged_in_client: AsyncClient) -> AsyncClient:
    async with portfolio_engine.begin() as conn:
        await conn.execute(text("TRUNCATE portfolio.import"))
    for n, (isin, exchange) in enumerate(LISTINGS, start=1):
        await add_tracked_symbol(
            portfolio_engine,
            _sid(n),
            isin,
            exchange,
        )
    return logged_in_client


def _sid(n: int) -> SymbolId:
    return SymbolId(UUID(f"00000000-0000-7000-8000-{n:012d}"))


async def import_text(client: AsyncClient, content: str, filename: str) -> dict[str, Any]:
    preview = await client.post(URL, json={"filename": filename, "content": content})
    assert preview.status_code == 201, preview.text
    return preview.json()


async def confirm(client: AsyncClient, preview: dict[str, Any]) -> dict[str, Any]:
    assert preview["can_confirm"] is True, preview["reasons"]
    r = await client.post(f"{URL}/{preview['id']}/confirm")
    assert r.status_code == 200, r.text
    return r.json()


async def holdings(client: AsyncClient) -> dict[str, Any]:
    r = await client.get("/api/v1/holdings")
    assert r.status_code == 200, r.text
    return r.json()


def per_isin(body: dict[str, Any]) -> dict[str, tuple[str, str, str]]:
    return {
        row["isin"]: (row["shares"], row["fees_paid"], row["dividends"]) for row in body["rows"]
    }


def basis_and_gain(body: dict[str, Any]) -> dict[str, tuple[str, str]]:
    return {row["isin"]: (row["cost_basis"], row["realized_gain"]) for row in body["rows"]}


async def sources(engine: AsyncEngine) -> set[str]:
    async with engine.connect() as conn:
        return {r[0] for r in await conn.execute(text("SELECT source FROM portfolio.transaction"))}


def sample_lines(path: Path) -> list[str]:
    return [line for line in path.read_text("utf-8").splitlines(keepends=True) if line.strip()]


async def test_degiro_transactions_sample_gives_the_hand_typed_holdings(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    preview = await import_text(client, DEGIRO_TRANSACTIONS.read_text("utf-8"), "transactions.csv")

    assert preview["format"] == "degiro-transactions"
    assert preview["counts"]["rows"] == 54
    assert preview["counts"]["errors"] == 0
    assert await confirm(client, preview) == {"written": 54, "skipped": 0}

    body = await holdings(client)
    assert per_isin(body) == {
        IT_SECTOR: ("761.520000", "2.64", "0.00"),
        ALL_WORLD: ("0.000000", "1.32", "0.00"),
        CORE_SP500: ("0.000000", "1.20", "0.00"),
        CORE_WORLD: ("0.000000", "0.72", "0.00"),
        HIGH_DIV: ("0.000000", "0.60", "0.00"),
    }
    assert body["totals"]["fees_paid"] == "6.48"
    # Average-cost method, fees never in the cost. Read from the 54 rows, per product: the open
    # IT sector lots cost 21745.954320 (kept 761.52 shares); the four closed products have no
    # basis left and realised 737.6724, 1011.048, 561.6306 and -4.38 (each rounded to 2 dp).
    assert basis_and_gain(body) == {
        IT_SECTOR: ("21745.95", "0.00"),
        ALL_WORLD: ("0.00", "737.67"),
        CORE_SP500: ("0.00", "1011.05"),
        CORE_WORLD: ("0.00", "561.63"),
        HIGH_DIV: ("0.00", "-4.38"),
    }
    assert await sources(portfolio_engine) == {"degiro_import"}


async def test_degiro_account_sample_imports_its_connectivity_fees_and_ignores_the_rest(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    preview = await import_text(client, DEGIRO_ACCOUNT.read_text("utf-8"), "account.csv")

    assert preview["format"] == "degiro-account"
    # 278 data rows: 8 fees; 270 ignored (trades and their costs, USD dividends, cash movements).
    assert preview["counts"]["rows"] == 8
    assert preview["counts"]["errors"] == 0
    assert await confirm(client, preview) == {"written": 8, "skipped": 0}

    body = await holdings(client)
    # Eight "Comisión de conectividad" rows of EUR 0.30 each, none with a Symbol.
    assert per_isin(body) == {}
    assert body["totals"]["fees_paid"] == "2.40"
    assert body["totals"]["dividends"] == "0.00"
    assert await sources(portfolio_engine) == {"degiro_import"}


async def test_degiro_transactions_then_account_give_the_combined_totals_without_double_fees(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    await confirm(
        client,
        await import_text(client, DEGIRO_TRANSACTIONS.read_text("utf-8"), "transactions.csv"),
    )
    await confirm(
        client, await import_text(client, DEGIRO_ACCOUNT.read_text("utf-8"), "account.csv")
    )

    body = await holdings(client)
    # Per-product fees stay those of the Transactions file (6.48: the Account file's 48 "Costes de
    # transacción" rows carry an order ID and are ignored); the Account file adds 2.40.
    assert per_isin(body) == {
        IT_SECTOR: ("761.520000", "2.64", "0.00"),
        ALL_WORLD: ("0.000000", "1.32", "0.00"),
        CORE_SP500: ("0.000000", "1.20", "0.00"),
        CORE_WORLD: ("0.000000", "0.72", "0.00"),
        HIGH_DIV: ("0.000000", "0.60", "0.00"),
    }
    assert body["totals"]["fees_paid"] == "8.88"
    assert await sources(portfolio_engine) == {"degiro_import"}


async def test_the_same_degiro_sample_twice_adds_nothing(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    content = DEGIRO_TRANSACTIONS.read_text("utf-8")
    await confirm(client, await import_text(client, content, "transactions.csv"))
    before = await holdings(client)

    again = await import_text(client, content, "transactions.csv")

    assert again["counts"]["duplicate"] == 54
    assert again["counts"]["new"] == 0
    assert (again["can_confirm"], again["reasons"]) == (False, ["Nothing new to import."])
    assert await holdings(client) == before


async def test_an_overlapping_cut_of_the_degiro_sample_adds_only_the_new_rows(
    client: AsyncClient,
):
    lines = sample_lines(DEGIRO_TRANSACTIONS)
    header, rows = lines[0], lines[1:]
    oldest_20 = header + "".join(rows[-20:])
    oldest_40 = header + "".join(rows[-40:])  # the 20 already imported plus 20 newer

    await confirm(client, await import_text(client, oldest_20, "a.csv"))
    overlap = await import_text(client, oldest_40, "b.csv")

    assert overlap["counts"]["duplicate"] == 20
    assert overlap["counts"]["new"] == 20
    assert await confirm(client, overlap) == {"written": 20, "skipped": 20}


async def test_ibkr_flex_1_sample_gives_the_hand_typed_holdings(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    preview = await import_text(client, IBKR_FLEX_1.read_text("utf-8"), "flex_1.csv")

    assert preview["format"] == "ibkr-flex"
    assert await confirm(client, preview) == {"written": 2, "skipped": 0}

    body = await holdings(client)
    # 84.00 + 105.60 shares; fees 1.5138900 and 2.39316, each rounded to 2 dp when stored.
    assert per_isin(body) == {IT_SECTOR: ("189.600000", "3.90", "0.00")}
    # 84 x 36.045 = 3027.78 and 105.60 x 45.325 = 4786.32; nothing sold.
    assert basis_and_gain(body) == {IT_SECTOR: ("7814.10", "0.00")}
    assert await sources(portfolio_engine) == {"ibkr_import"}


async def test_ibkr_flex_2_sample_gives_the_hand_typed_holdings_and_account_fees(
    client: AsyncClient, portfolio_engine: AsyncEngine
):
    preview = await import_text(client, IBKR_FLEX_2.read_text("utf-8"), "flex_2.csv")

    assert await confirm(client, preview) == {"written": 31, "skipped": 0}

    body = await holdings(client)
    # The 14 buys; their fees, each rounded to 2 dp when stored, add to 7.92. The 17 "Other Fees"
    # rows, rounded the same way, add to 4.40 and have no Symbol.
    assert per_isin(body) == {IT_SECTOR: ("481.080000", "7.92", "0.00")}
    # Sum of quantity x price over the 14 buys is 15148.4748; nothing sold.
    assert basis_and_gain(body) == {IT_SECTOR: ("15148.47", "0.00")}
    assert body["totals"]["fees_paid"] == "12.32"
    assert await sources(portfolio_engine) == {"ibkr_import"}


async def test_the_same_ibkr_sample_twice_adds_nothing(client: AsyncClient):
    content = IBKR_FLEX_2.read_text("utf-8")
    await confirm(client, await import_text(client, content, "flex_2.csv"))
    before = await holdings(client)

    again = await import_text(client, content, "flex_2.csv")

    assert again["counts"]["new"] == 0
    assert (again["can_confirm"], again["reasons"]) == (False, ["Nothing new to import."])
    assert await holdings(client) == before


async def test_the_same_degiro_account_sample_twice_adds_nothing(client: AsyncClient):
    content = DEGIRO_ACCOUNT.read_text("utf-8")
    await confirm(client, await import_text(client, content, "account.csv"))
    before = await holdings(client)

    again = await import_text(client, content, "account.csv")

    assert again["counts"]["duplicate"] == 8
    assert again["counts"]["new"] == 0
    assert (again["can_confirm"], again["reasons"]) == (False, ["Nothing new to import."])
    assert await holdings(client) == before


async def test_the_same_ibkr_flex_1_sample_twice_adds_nothing(client: AsyncClient):
    content = IBKR_FLEX_1.read_text("utf-8")
    await confirm(client, await import_text(client, content, "flex_1.csv"))
    before = await holdings(client)

    again = await import_text(client, content, "flex_1.csv")

    assert again["counts"]["duplicate"] == 2
    assert again["counts"]["new"] == 0
    assert (again["can_confirm"], again["reasons"]) == (False, ["Nothing new to import."])
    assert await holdings(client) == before
