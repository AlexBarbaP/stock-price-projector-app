"""The raw line an unreadable row keeps (spec 14 ticket 11, cleanup 27): cut, NUL-free and with
the IBKR account number masked. Domain and parser seams, then the HTTP round trip."""

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from app.portfolio.adapters.outbound.ibkr_flex_parser import IbkrFlexParser
from app.portfolio.domain.imports import MAX_RAW_LENGTH, ParseResult, RowError, quote_lines

URL = "/api/v1/imports"
ACCOUNT = "U0000001"
TRADES = (
    '"ClientAccountID","CurrencyPrimary","AssetClass","Symbol","Description","ISIN",'
    '"ListingExchange","TransactionID","TradeDate","Buy/Sell","Quantity","TradePrice",'
    '"IBCommission","IBCommissionCurrency"'
)
BAD_TRADE = (
    f'"{ACCOUNT}","EUR","STK","IWDA","FAKE WORLD ETF","IE00B4L5Y983","AEB",'
    '"1","20260310","BUY","n/a","78.1234","-1.25","EUR"'
)


def test_a_raw_line_is_cut_to_the_maximum_length():
    error = RowError(1, "Bad.", "x" * (MAX_RAW_LENGTH + 500))

    assert error.raw == "x" * MAX_RAW_LENGTH


def test_a_nul_in_a_raw_line_is_shown_as_the_replacement_character():
    error = RowError(1, "Bad.", "a\x00b")

    assert error.raw == "a\N{REPLACEMENT CHARACTER}b"


def test_quote_lines_keeps_a_raw_a_parser_already_set():
    result = ParseResult((), (), (RowError(2, "Bad.", "masked"),))

    assert quote_lines(result, "head\nreal\n").errors[0].raw == "masked"


def test_an_ibkr_row_error_keeps_its_line_with_the_account_number_masked():
    result = IbkrFlexParser().parse(f"{TRADES}\n{BAD_TRADE}\n")

    [error] = result.errors
    assert ACCOUNT not in (error.raw or "")
    assert error.raw is not None
    assert error.raw.startswith('"****","EUR","STK"')
    assert error.raw.endswith('"n/a","78.1234","-1.25","EUR"')


def test_an_ibkr_account_number_in_any_column_is_masked_by_header_name():
    header = TRADES.replace('"ClientAccountID",', "").replace(
        '"CurrencyPrimary"', '"CurrencyPrimary","ClientAccountID"'
    )
    row = BAD_TRADE.replace(f'"{ACCOUNT}","EUR"', f'"EUR","{ACCOUNT}"')

    [error] = IbkrFlexParser().parse(f"{header}\n{row}\n").errors

    assert error.raw is not None
    assert ACCOUNT not in error.raw
    assert error.raw.startswith('"EUR","****","STK"')


def test_an_ibkr_file_without_an_account_column_leaves_the_line_to_quote_lines():
    header = TRADES.replace('"ClientAccountID",', "")
    row = BAD_TRADE.replace(f'"{ACCOUNT}",', "")

    result = quote_lines(IbkrFlexParser().parse(f"{header}\n{row}\n"), f"{header}\n{row}\n")

    assert [e.raw for e in result.errors] == [row]


async def test_an_ibkr_account_number_is_not_stored_or_returned(
    portfolio_engine: AsyncEngine, logged_in_client: AsyncClient
):
    async with portfolio_engine.begin() as conn:
        await conn.execute(text("TRUNCATE portfolio.import"))

    r = await logged_in_client.post(
        URL, json={"filename": "t.csv", "content": f"{TRADES}\n{BAD_TRADE}\n"}
    )

    assert r.status_code == 201, r.text
    assert ACCOUNT not in r.text
    async with portfolio_engine.connect() as conn:
        stored = (await conn.execute(text("SELECT errors::text FROM portfolio.import"))).scalar()
    assert stored is not None
    assert ACCOUNT not in stored
    assert '"****"' in stored.replace('\\"', '"')
