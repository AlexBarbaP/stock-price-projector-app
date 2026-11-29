"""The raw line an unreadable row keeps (spec 14 ticket 11, cleanup 27): cut, NUL-free and with
the IBKR account number masked. Domain and parser seams, then the HTTP round trip."""

import pytest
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


def test_an_ibkr_file_without_an_account_column_keeps_its_line_as_written():
    header = TRADES.replace('"ClientAccountID",', "")
    row = BAD_TRADE.replace(f'"{ACCOUNT}",', "")

    result = quote_lines(IbkrFlexParser().parse(f"{header}\n{row}\n"), f"{header}\n{row}\n")

    assert [e.raw for e in result.errors] == [row]


GOOD_TRADE = BAD_TRADE.replace('"n/a"', '"10"')


@pytest.mark.parametrize("account", [ACCOUNT, "ACCOUNT-A"])
def test_a_csv_fault_after_an_account_boundary_line_masks_its_account(account: str):
    content = f'{TRADES}\n{GOOD_TRADE}\n"EOA","{account}"\n"x","{"y" * 140_000}"\n'

    [error] = IbkrFlexParser().parse(content).errors

    assert error.reason.startswith("The file cannot be read")
    assert error.raw == '"EOA","****"'


def test_a_row_with_an_extra_cell_masks_its_account_and_keeps_its_other_values():
    misaligned = BAD_TRADE.replace(f'"{ACCOUNT}",', f'"EUR","{ACCOUNT}",') + ',"extra"'

    [error] = IbkrFlexParser().parse(f"{TRADES}\n{misaligned}\n").errors

    assert error.reason == "Expected 14 cells, got 16."
    assert error.raw is not None
    assert error.raw.startswith('"EUR","****","EUR","STK"')
    assert error.raw.endswith('"-1.25","EUR","extra"')


def test_an_account_in_a_section_without_transaction_ids_is_masked():
    positions = '"Symbol","Position","ClientAccountID"\n"IWDA","10","ACCOUNT-A"\n'
    content = f"{TRADES}\n{GOOD_TRADE}\n{positions}"

    errors = IbkrFlexParser().parse(content).errors

    assert [e.raw for e in errors] == [
        '"Symbol","Position","ClientAccountID"',
        '"IWDA","10","****"',
    ]


def test_an_account_value_named_in_one_row_is_masked_in_any_other_row():
    named = GOOD_TRADE.replace(f'"{ACCOUNT}"', '"ACCOUNT-A"')
    misaligned = '"x","ACCOUNT-A","EUR"'

    [error] = IbkrFlexParser().parse(f"{TRADES}\n{named}\n{misaligned}\n").errors

    assert error.raw == '"x","****","EUR"'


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


NO_ACCOUNT_TRADES = TRADES.replace('"ClientAccountID",', "")
NO_ACCOUNT_TRADE = BAD_TRADE.replace(f'"{ACCOUNT}",', "")


@pytest.mark.parametrize("account", ["DU0000001", "F00000012", "I0000001"])
def test_an_ibkr_paper_or_advisor_account_on_a_misaligned_row_is_masked_in_the_raw_line(
    account: str,
):
    row = NO_ACCOUNT_TRADE.replace('"EUR","STK"', f'"EUR","{account}","STK"')

    [error] = IbkrFlexParser().parse(f"{NO_ACCOUNT_TRADES}\n{row}\n").errors

    assert error.raw is not None
    assert account not in error.raw
    assert '"EUR","****","STK"' in error.raw


@pytest.mark.parametrize("account", [ACCOUNT, "DU0000001", "F0000001", "I0000001"])
def test_an_account_value_in_the_asset_class_cell_is_masked_in_the_reason(account: str):
    row = NO_ACCOUNT_TRADE.replace('"STK"', f'"{account}"')

    [error] = IbkrFlexParser().parse(f"{NO_ACCOUNT_TRADES}\n{row}\n").errors

    assert error.reason == "Asset class **** is not supported (stocks and ETFs only)."
    assert account not in (error.raw or "")


def test_an_account_value_named_in_the_file_is_masked_in_a_reason():
    named = GOOD_TRADE.replace(f'"{ACCOUNT}"', '"ACCOUNT-A"')
    swapped = BAD_TRADE.replace(f'"{ACCOUNT}"', '"ACCOUNT-A"').replace('"BUY"', '"ACCOUNT-A"')
    swapped = swapped.replace('"1","20260310"', '"2","20260310"')

    [error] = IbkrFlexParser().parse(f"{TRADES}\n{named}\n{swapped}\n").errors

    assert error.reason == "Unknown Buy/Sell value: ****."


def test_an_ordinary_value_in_a_reason_is_not_masked():
    row = NO_ACCOUNT_TRADE.replace('"BUY"', '"HOLD"')

    [error] = IbkrFlexParser().parse(f"{NO_ACCOUNT_TRADES}\n{row}\n").errors

    assert error.reason == "Unknown Buy/Sell value: HOLD."


@pytest.mark.parametrize("value", ["1", "EUR", "20260310"])
def test_a_value_in_the_account_column_that_is_no_account_leaves_other_rows_readable(value: str):
    swapped = BAD_TRADE.replace(f'"{ACCOUNT}"', f'"{value}"', 1)
    short = BAD_TRADE.removesuffix(',"EUR"')

    errors = IbkrFlexParser().parse(f"{TRADES}\n{swapped}\n{short}\n").errors

    [short_error] = [e for e in errors if e.line == 3]
    assert short_error.reason == "Expected 14 cells, got 13."
    assert short_error.raw == short.replace(f'"{ACCOUNT}"', '"****"')


@pytest.mark.parametrize(
    ("around", "masked"),
    [
        ("ref:ACCOUNT-A7", "ref:****"),
        ("x ACCOUNT-A7, 20260310", "x ****, 20260310"),
        ("(ACCOUNT-A7).", "(****)."),
        ("ACCOUNT-A7.5", "ACCOUNT-A7.5"),
        ("XACCOUNT-A7", "XACCOUNT-A7"),
    ],
)
def test_a_named_account_is_masked_as_a_whole_token_next_to_digits_and_punctuation(
    around: str, masked: str
):
    named = GOOD_TRADE.replace(f'"{ACCOUNT}"', '"ACCOUNT-A7"')
    misaligned = f'"x","{around}","EUR"'

    [error] = IbkrFlexParser().parse(f"{TRADES}\n{named}\n{misaligned}\n").errors

    assert error.raw == f'"x","{masked}","EUR"'


def test_a_named_account_with_pattern_characters_is_masked_as_written():
    named = GOOD_TRADE.replace(f'"{ACCOUNT}"', '"ACC+UNT(1)"')
    misaligned = '"x","ACC+UNT(1)","EUR"'

    [error] = IbkrFlexParser().parse(f"{TRADES}\n{named}\n{misaligned}\n").errors

    assert error.raw == '"x","****","EUR"'
