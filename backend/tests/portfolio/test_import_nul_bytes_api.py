"""A NUL character in a cell, through each real parser and the backend (HTTP seam).

Postgres refuses NUL in JSONB text, so a NUL that reached a stored Parsed row, Ignored row or
Row error made the upload a 500. It must end as a Row error naming its line instead.
"""

from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

URL = "/api/v1/imports"
SAMPLES = Path(__file__).parent / "fixtures" / "broker_exports"
DEGIRO_TRANSACTIONS = SAMPLES / "degiro" / "transactions" / "degiro-transactions.csv"
DEGIRO_ACCOUNT = SAMPLES / "degiro" / "account" / "degiro-account.csv"
IBKR_FLEX = SAMPLES / "ibkr" / "flex" / "ibkr-flex_1.csv"


@pytest.fixture
async def client(portfolio_engine: AsyncEngine, logged_in_client: AsyncClient) -> AsyncClient:
    async with portfolio_engine.begin() as conn:
        await conn.execute(text("TRUNCATE portfolio.import"))
    return logged_in_client


@pytest.mark.parametrize(
    ("sample", "cell", "planted"),
    [
        pytest.param(
            DEGIRO_TRANSACTIONS,
            "ISHARES S&P 500 INFO TECHNOLG",
            "ISHARES\x00S&P 500 INFO TECHNOLG",
            id="degiro-transactions-product",
        ),
        pytest.param(
            DEGIRO_ACCOUNT,
            "Flatex Interest Income",
            "Flatex\x00Interest Income",
            id="degiro-account-description",
        ),
        pytest.param(
            IBKR_FLEX,
            '"ISHARES S&P 500 IT SECTOR"',
            '"ISHARES\x00S&P 500 IT SECTOR"',
            id="ibkr-description",
        ),
        pytest.param(IBKR_FLEX, '"BUY"', '"BU\x00Y"', id="ibkr-buy-sell-quoted-in-the-reason"),
    ],
)
async def test_a_nul_character_in_a_cell_is_a_row_error_not_a_server_error(
    client: AsyncClient, sample: Path, cell: str, planted: str
):
    content = sample.read_text(encoding="utf-8").replace(cell, planted, 1)

    r = await client.post(URL, json={"filename": sample.name, "content": content})

    assert r.status_code == 201, r.text
    body = r.json()
    assert [e["line"] for e in body["errors"]] == [2]
    assert body["can_confirm"] is False
    assert "\x00" not in r.text
    shown = await client.get(f"{URL}/{body['id']}")
    assert shown.json()["errors"] == body["errors"]
