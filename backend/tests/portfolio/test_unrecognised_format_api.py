"""An unrecognised file through the real parsers: the problem names the columns not found."""

from typing import Any

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

URL = "/api/v1/imports"


async def _refused(client: AsyncClient, content: str) -> dict[str, Any]:
    r = await client.post(URL, json={"filename": "portfolio-overview.csv", "content": content})
    assert r.status_code == 422, r.text
    body = r.json()
    assert body["type"] == "unrecognised-format"
    return body


async def test_a_file_like_no_export_names_no_closest_format(
    portfolio_engine: AsyncEngine, logged_in_client: AsyncClient
):
    async with portfolio_engine.begin() as conn:
        await conn.execute(text("TRUNCATE portfolio.import"))

    body = await _refused(logged_in_client, "Name,Amount\nFake,1\n")

    assert body["closest_format"] is None
    assert body["missing_columns"] == []


async def test_a_degiro_transactions_file_without_its_order_id_names_only_that_column(
    logged_in_client: AsyncClient,
):
    header = (
        "Date,Time,Product,ISIN,Reference exchange,Venue,Quantity,Price,,Local value,,Total EUR"
    )

    body = await _refused(logged_in_client, header + "\n")

    assert (body["closest_format"], body["missing_columns"]) == (
        "degiro-transactions",
        ["Order ID"],
    )


async def test_an_ibkr_trades_file_without_buy_sell_names_that_column(
    logged_in_client: AsyncClient,
):
    header = '"CurrencyPrimary","Description","ISIN","Quantity","TransactionID"'

    body = await _refused(logged_in_client, header + "\n")

    assert (body["closest_format"], body["missing_columns"]) == ("ibkr-flex", ["Buy/Sell"])


async def test_an_empty_file_has_no_closest_format(
    logged_in_client: AsyncClient,
):
    body = await _refused(logged_in_client, "")

    assert body["closest_format"] is None
    assert body["missing_columns"] == []


async def test_a_degiro_account_file_without_its_balance_names_that_column(
    logged_in_client: AsyncClient,
):
    header = "Date,Time,Value date,Product,ISIN,Description,FX,Change,"

    body = await _refused(logged_in_client, header + "\n")

    assert (body["closest_format"], body["missing_columns"]) == ("degiro-account", ["Balance"])
