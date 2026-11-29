"""Preview fields read through the real parsers (spec 14 ticket 11): the raw text of an
unreadable row, kept through the round trip to the database."""

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

URL = "/api/v1/imports"
HEADER = (
    "Date,Time,Product,ISIN,Reference exchange,Venue,Quantity,Price,,Local value,,"
    "Value EUR,Exchange rate,AutoFX Fee,Transaction and/or third party fees EUR,Total EUR,"
    "Order ID"
)
GOOD = (
    '20-11-2026,09:31,FAKE WORLD ETF,ZZTEST000004,XET,XETA,"2","10,0000",EUR,"-20,00",EUR,'
    '"-20,00","0,0000","0,0000","-1,00","-21,00",00000000-0000-4000-8000-000000000001'
)
BAD = GOOD.replace('"10,0000"', '"n/a"').replace("0001", "0002")


async def test_an_unreadable_row_carries_its_line_as_found_in_the_file(
    portfolio_engine: AsyncEngine, logged_in_client: AsyncClient
):
    async with portfolio_engine.begin() as conn:
        await conn.execute(text("TRUNCATE portfolio.import"))
    content = "\r\n".join([HEADER, GOOD, BAD]) + "\r\n"

    r = await logged_in_client.post(URL, json={"filename": "t.csv", "content": content})

    assert r.status_code == 201, r.text
    [error] = r.json()["errors"]
    assert (error["line"], error["raw"]) == (3, BAD)
    again = await logged_in_client.get(f"{URL}/{r.json()['id']}")
    assert again.json()["errors"] == [error]
