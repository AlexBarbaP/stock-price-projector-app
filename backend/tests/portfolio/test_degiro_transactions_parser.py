# ruff: noqa: E501
"""The DEGIRO Transactions parser behind the `BrokerStatementParser` port (spec 05 ticket 06).

Seam (a): file text in, rows, ignored rows and row errors out. Expected values are typed by hand
from the synthetic fixtures in `fixtures/broker_exports/synthetic/degiro/transactions/` (no real
sample exists yet; ticket 09 validates the parser on real ones).
"""

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.portfolio.adapters.outbound.degiro_transactions import DegiroTransactionsParser
from app.portfolio.domain.imports import ImportFormat, ParsedProduct, RowKind
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money

FIXTURES = Path(__file__).parent / "fixtures/broker_exports/synthetic/degiro/transactions"
HEADER = (
    "Date,Time,Product,ISIN,Reference exchange,Venue,Quantity,Price,,Local value,,Value EUR,"
    "Exchange rate,Transaction and/or third party fees EUR,Total EUR,Order ID"
)
EUR = Currency("EUR")
USD = Currency("USD")
SRC = TransactionSource.DEGIRO_IMPORT
parser = DegiroTransactionsParser()


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def eur(text: str) -> Money:
    return Money(Decimal(text), EUR)


def row(fields: str) -> str:
    """A one-row file on the English header; `fields` replaces the row's values."""
    return f"{HEADER}\n{fields}\n"


GOOD = '02-01-2023,09:05,SAMPLE WORLD ETF,ZZTEST000004,XAM,XAMS,10,"103,5400",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1'


def test_the_format_is_degiro_transactions() -> None:
    assert parser.format is ImportFormat.DEGIRO_TRANSACTIONS


def test_english_sample_rows_equal_hand_typed_values() -> None:
    result = parser.parse(read("english.csv"))

    world = ParsedProduct("SAMPLE WORLD ETF", ISIN("ZZTEST000004"), "XAM", EUR)
    developed = ParsedProduct("SAMPLE DEVELOPED ETF", ISIN("ZZTEST000020"), "EAM", EUR)
    emerging = ParsedProduct("SAMPLE EMERGING ETF", ISIN("ZZTEST000038"), "XET", EUR)
    us = ParsedProduct("SAMPLE US ETF", ISIN("ZZTEST000012"), "NSY", USD)
    assert result.errors == ()
    assert result.ignored == ()
    got = [
        (r.line, r.kind, r.trade_date, r.product, r.quantity, r.price, r.amount, r.fees, r.source)
        for r in result.rows
    ]
    assert got == [
        (
            2,
            RowKind.BUY,
            date(2023, 1, 2),
            world,
            Decimal("10"),
            eur("103.54"),
            eur("1035.40"),
            eur("1.00"),
            SRC,
        ),
        (
            3,
            RowKind.BUY,
            date(2023, 1, 3),
            developed,
            Decimal("3"),
            eur("80"),
            eur("240"),
            eur("1"),
            SRC,
        ),
        (
            4,
            RowKind.BUY,
            date(2023, 1, 3),
            developed,
            Decimal("7"),
            eur("80"),
            eur("560"),
            eur("0"),
            SRC,
        ),
        (
            5,
            RowKind.SELL,
            date(2023, 2, 10),
            world,
            Decimal("4"),
            eur("110.25"),
            eur("441"),
            eur("1"),
            SRC,
        ),
        (
            6,
            RowKind.BUY,
            date(2023, 2, 11),
            emerging,
            Decimal("1250"),
            eur("12.5"),
            eur("15625"),
            eur("2.5"),
            SRC,
        ),
        (
            7,
            RowKind.BUY,
            date(2023, 2, 12),
            us,
            Decimal("2"),
            Money(Decimal("150"), USD),
            Money(Decimal("300"), USD),
            eur("1"),
            SRC,
        ),
    ]


def test_fingerprints_are_source_date_isin_kind_quantity_amount_and_ordinal() -> None:
    result = parser.parse(read("english.csv"))

    assert [r.fingerprint for r in result.rows] == [
        "degiro_import|2023-01-02|ZZTEST000004|buy|10|1035.4|1",
        "degiro_import|2023-01-03|ZZTEST000020|buy|3|240|1",
        "degiro_import|2023-01-03|ZZTEST000020|buy|7|560|1",
        "degiro_import|2023-02-10|ZZTEST000004|sell|4|441|1",
        "degiro_import|2023-02-11|ZZTEST000038|buy|1250|15625|1",
        "degiro_import|2023-02-12|ZZTEST000012|buy|2|300|1",
    ]


def test_identical_rows_on_one_day_get_the_next_ordinal() -> None:
    result = parser.parse(read("identical_rows.csv"))

    assert [r.fingerprint for r in result.rows] == [
        "degiro_import|2023-03-07|ZZTEST000004|buy|1|100|1",
        "degiro_import|2023-03-07|ZZTEST000004|buy|1|100|2",
    ]


def test_two_parses_of_one_file_agree() -> None:
    text = read("english.csv")
    assert parser.parse(text) == parser.parse(text)


def test_dutch_sample_rows_equal_hand_typed_values() -> None:
    result = parser.parse(read("dutch.csv"))

    world = ParsedProduct("SAMPLE WERELD ETF", ISIN("ZZTEST000004"), "XAM", EUR)
    assert result.errors == ()
    got = [
        (r.line, r.kind, r.trade_date, r.product, r.quantity, r.price, r.fees) for r in result.rows
    ]
    assert got == [
        (2, RowKind.BUY, date(2023, 3, 5), world, Decimal("5"), eur("101.2"), eur("1")),
        (3, RowKind.SELL, date(2023, 3, 6), world, Decimal("2"), eur("102.5"), eur("1")),
    ]


def test_a_byte_order_mark_and_crlf_line_endings_are_tolerated() -> None:
    text = "﻿" + read("dutch.csv").replace("\n", "\r\n")

    assert parser.detect(text)
    result = parser.parse(text)
    assert result.errors == ()
    assert [r.line for r in result.rows] == [2, 3]


def test_detect_claims_both_header_languages() -> None:
    assert parser.detect(read("english.csv"))
    assert parser.detect(read("dutch.csv"))


@pytest.mark.parametrize(
    "content",
    [
        "",
        "   \n",
        "just some text",
        "\x00\x01\x02",
        # The DEGIRO Account statement.
        "Date,Time,Value date,Product,ISIN,Description,FX,Change,,Balance,,Order Id\n",
        # An IBKR Flex Query.
        "ClientAccountID,TransactionID,Symbol,ISIN,Quantity,TradePrice\n",
        # An IBKR Activity statement.
        "Statement,Header,Field Name,Field Value\nStatement,Data,BrokerName,Interactive Brokers\n",
    ],
)
def test_detect_refuses_other_formats_and_garbage(content: str) -> None:
    assert not parser.detect(content)


def test_an_empty_file_is_one_row_error() -> None:
    result = parser.parse("")

    assert result.rows == ()
    assert [e.line for e in result.errors] == [1]


def test_a_header_only_file_has_no_rows_and_no_errors() -> None:
    result = parser.parse(HEADER + "\n")

    assert (result.rows, result.ignored, result.errors) == ((), (), ())


def test_blank_lines_are_skipped_but_still_count() -> None:
    result = parser.parse(f"{HEADER}\n\n{GOOD}\n\n")

    assert result.errors == ()
    assert [r.line for r in result.rows] == [3]


def test_an_unknown_column_is_a_row_error_on_the_header_line() -> None:
    result = parser.parse(HEADER + ",Surprise\n" + GOOD + ",x\n")

    assert [e.line for e in result.errors] == [1]
    assert "Surprise" in result.errors[0].reason


def test_a_missing_required_column_is_a_row_error_and_no_rows() -> None:
    header = HEADER.replace("Quantity,", "")
    result = parser.parse(header + "\n" + GOOD + "\n")

    assert result.rows == ()
    assert [e.line for e in result.errors] == [1]


@pytest.mark.parametrize(
    "fields",
    [
        '02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,10,"abc",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,10,"103.54",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,NaN,"103,5400",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,10,"Infinity",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,10,"1E+5",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        "02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,"
        + "9" * 40
        + ',"103,5400",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,10,"103,5400",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40"',
        '2023-01-02,09:05,W,ZZTEST000004,XAM,XAMS,10,"103,5400",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '31-02-2023,09:05,W,ZZTEST000004,XAM,XAMS,10,"103,5400",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '02-01-2023,09:05,,ZZTEST000004,XAM,XAMS,10,"103,5400",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '02-01-2023,09:05,W,IE00BK5BQT81,XAM,XAMS,10,"103,5400",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '02-01-2023,09:05,W,ZZTEST000004,,XAMS,10,"103,5400",EUR,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,0,"103,5400",EUR,"0,00",EUR,"0,00",,"-1,00","-1,00",ID1',
        '02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,10,"0,0000",EUR,"0,00",EUR,"0,00",,"-1,00","-1,00",ID1',
        '02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,10,"103,5400",,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,10,"103,5400",XXQ,"-1.035,40",EUR,"-1.035,40",,"-1,00","-1.036,40",ID1',
        '02-01-2023,09:05,W,ZZTEST000004,XAM,XAMS,10,"103,5400",EUR,"-1.035,40",EUR,"-1.035,40",,"1,00","-1.034,40",ID1',
    ],
    ids=[
        "bad-decimal",
        "dot-decimal",
        "nan",
        "infinity",
        "exponent",
        "overflow",
        "too-few-fields",
        "iso-date",
        "impossible-date",
        "missing-product",
        "bad-isin-check-digit",
        "missing-exchange",
        "zero-quantity",
        "zero-price",
        "missing-currency",
        "unknown-currency",
        "positive-fee-refund",
    ],
)
def test_a_bad_row_is_a_row_error_with_its_line_and_no_row(fields: str) -> None:
    result = parser.parse(row(fields))

    assert result.rows == ()
    assert len(result.errors) == 1
    assert result.errors[0].line == 2
    assert not result.errors[0].reason.startswith("Line")


def test_a_bad_row_does_not_stop_the_good_rows_around_it() -> None:
    bad = GOOD.replace('"103,5400"', '"abc"')
    result = parser.parse(f"{HEADER}\n{GOOD}\n{bad}\n{GOOD}\n")

    assert [r.line for r in result.rows] == [2, 4]
    assert [e.line for e in result.errors] == [3]
    assert [r.fingerprint[-1] for r in result.rows] == ["1", "2"]


def test_a_quoted_field_spanning_lines_keeps_the_next_rows_line_right() -> None:
    first = GOOD.replace("SAMPLE WORLD ETF", '"SAMPLE\nWORLD ETF"')
    result = parser.parse(f"{HEADER}\n{first}\n{GOOD}\n")

    assert [r.line for r in result.rows] == [2, 4]


def test_a_missing_order_id_value_is_allowed() -> None:
    result = parser.parse(row(GOOD.removesuffix("ID1")))

    assert result.errors == ()
    assert len(result.rows) == 1


def test_a_fee_of_zero_and_an_empty_fee_both_read_as_zero_euro() -> None:
    zero = GOOD.replace('"-1,00"', '"0,00"')
    empty = GOOD.replace('"-1,00"', "")
    result = parser.parse(f"{HEADER}\n{zero}\n{empty}\n")

    assert [r.fees for r in result.rows] == [eur("0"), eur("0")]


@pytest.mark.parametrize(("code", "expected"), [("XAM", "XAMS"), ("EAM", "XAMS"), ("XET", "XETR")])
def test_market_exchange_maps_degiro_codes(code: str, expected: str) -> None:
    assert parser.market_exchange(code) == expected


@pytest.mark.parametrize("code", ["", "  ", "QQQ"])
def test_market_exchange_is_none_for_an_empty_or_unknown_code(code: str) -> None:
    assert parser.market_exchange(code) is None


def test_parse_never_raises_on_binary_garbage() -> None:
    result = parser.parse('\x00\x01,"unterminated\n\x02')

    assert result.rows == ()
    assert result.errors


def test_autofx_fee_header_is_detected_and_adds_to_the_fees() -> None:
    content = read("english_autofx.csv")
    result = parser.parse(content)
    assert parser.detect(content)
    assert result.errors == ()
    assert [r.fees for r in result.rows] == [eur("1.00"), eur("1.83")]


def test_a_positive_autofx_fee_is_a_row_error() -> None:
    lines = read("english_autofx.csv").splitlines()
    bad = lines[0] + "\n" + lines[1].replace('"0,00"', '"0,50"') + "\n"
    result = parser.parse(bad)
    assert result.rows == ()
    assert "refund" in result.errors[0].reason


def test_an_empty_autofx_fee_is_zero() -> None:
    lines = read("english_autofx.csv").splitlines()
    result = parser.parse(lines[0] + "\n" + lines[1].replace('"0,00"', "") + "\n")
    assert [r.fees for r in result.rows] == [eur("1.00")]


def test_the_dutch_autofx_name_is_accepted() -> None:
    lines = read("english_autofx.csv").splitlines()
    result = parser.parse(lines[0].replace("AutoFX Fee", "AutoFX-kosten") + "\n" + lines[2] + "\n")
    assert [r.fees for r in result.rows] == [eur("1.83")]


def test_the_costs_spelling_of_the_autofx_name_is_accepted() -> None:
    lines = read("english_autofx.csv").splitlines()
    result = parser.parse(lines[0].replace("AutoFX Fee", "AutoFX costs") + "\n" + lines[2] + "\n")
    assert [r.fees for r in result.rows] == [eur("1.83")]


def test_a_non_euro_fee_without_an_autofx_column_parses_as_before() -> None:
    header = (
        "Date,Time,Product,ISIN,Reference exchange,Venue,Quantity,Price,,Local value,,Value,"
        "Exchange rate,Transaction and/or third party fees,,Total,Order ID"
    )
    row_text = (
        '13-02-2023,09:30,SAMPLE US ETF,ZZTEST000012,NSY,XNYS,2,"150,0000",USD,"-300,00",USD,'
        '"-276,00","1,0870","-0,50",USD,"-300,50",ID1'
    )
    result = parser.parse(f"{header}\n{row_text}\n")
    assert result.errors == ()
    assert [r.fees for r in result.rows] == [Money(Decimal("0.50"), Currency("USD"))]


def test_a_zero_autofx_with_a_non_euro_fee_parses_as_before() -> None:
    header = (
        "Date,Time,Product,ISIN,Reference exchange,Venue,Quantity,Price,,Local value,,Value,"
        "Exchange rate,AutoFX Fee,Transaction and/or third party fees,,Total,Order ID"
    )
    row_text = (
        '13-02-2023,09:30,SAMPLE US ETF,ZZTEST000012,NSY,XNYS,2,"150,0000",USD,"-300,00",USD,'
        '"-276,00","1,0870","0,00","-0,50",USD,"-300,50",ID1'
    )
    result = parser.parse(f"{header}\n{row_text}\n")
    assert result.errors == ()
    assert [r.fees for r in result.rows] == [Money(Decimal("0.50"), Currency("USD"))]


def cont(text: str) -> str:
    """A wrapped-text record: every cell empty except Product (the third of sixteen)."""
    return f",,{text}" + "," * 13


def test_a_continuation_record_extends_the_previous_product_name() -> None:
    result = parser.parse(f"{HEADER}\n{GOOD}\n{cont('ACCUMULATING')}\n{cont('(USD)')}\n")

    assert result.errors == ()
    assert result.ignored == ()
    assert len(result.rows) == 1
    assert result.rows[0].line == 2
    assert result.rows[0].product is not None
    assert result.rows[0].product.name == "SAMPLE WORLD ETF ACCUMULATING (USD)"
    plain = parser.parse(row(GOOD)).rows[0]
    assert result.rows[0].fingerprint == plain.fingerprint


def test_a_continuation_straight_after_the_header_is_a_row_error() -> None:
    result = parser.parse(f"{HEADER}\n{cont('ACCUMULATING')}\n{GOOD}\n")

    assert [r.line for r in result.rows] == [3]
    assert [e.line for e in result.errors] == [2]


def test_a_record_with_another_cell_filled_is_not_a_continuation() -> None:
    other = ",," + "TEXT" + ",ZZTEST000004" + "," * 12
    result = parser.parse(f"{HEADER}\n{GOOD}\n{other}\n")

    assert len(result.rows) == 1
    assert [e.line for e in result.errors] == [3]


def test_a_row_refused_by_the_parsed_row_rules_does_not_take_an_ordinal() -> None:
    zero_price = GOOD.replace('"103,5400"', '"0,0000"')
    result = parser.parse(f"{HEADER}\n{GOOD}\n{zero_price}\n{GOOD}\n")

    assert [e.line for e in result.errors] == [3]
    assert [r.fingerprint for r in result.rows] == [
        "degiro_import|2023-01-02|ZZTEST000004|buy|10|1035.4|1",
        "degiro_import|2023-01-02|ZZTEST000004|buy|10|1035.4|2",
    ]


@pytest.mark.parametrize(
    "fields",
    [
        GOOD.replace(",10,", ",\u0661\u0660,"),  # Arabic-Indic digits in the quantity
        GOOD.replace(
            "02-01-2023", "\u0660\u0662-\u0660\u0661-\u0662\u0660\u0662\u0663"
        ),  # and in the date
    ],
    ids=["quantity", "date"],
)
def test_digits_outside_ascii_are_a_row_error(fields: str) -> None:
    result = parser.parse(row(fields))

    assert result.rows == ()
    assert [e.line for e in result.errors] == [2]


def test_a_long_sell_quantity_keeps_every_digit() -> None:
    long = "1,234567890123456789012345678901"
    sell = GOOD.replace(",10,", f',"-{long}",').replace('"-1.035,40"', '"1.035,40"')
    result = parser.parse(row(sell))

    assert result.errors == ()
    assert [r.quantity for r in result.rows] == [Decimal("1.234567890123456789012345678901")]


def test_a_local_value_in_another_currency_than_the_price_is_a_row_error() -> None:
    result = parser.parse(
        row(GOOD.replace('"-1.035,40",EUR,"-1.035,40"', '"-1.035,40",USD,"-1.035,40"'))
    )

    assert result.rows == ()
    assert [e.line for e in result.errors] == [2]
    assert "currenc" in result.errors[0].reason


def test_a_missing_local_value_currency_is_a_row_error() -> None:
    result = parser.parse(
        row(GOOD.replace('"-1.035,40",EUR,"-1.035,40"', '"-1.035,40",,"-1.035,40"'))
    )

    assert result.rows == ()
    assert [e.line for e in result.errors] == [2]


@pytest.mark.parametrize(
    "fields",
    [
        GOOD.replace('"-1.035,40",EUR,"-1.035,40"', '"1.035,40",EUR,"-1.035,40"'),
        GOOD.replace(",10,", ",-10,"),
        GOOD.replace('"-1.035,40",EUR,"-1.035,40"', '"0,00",EUR,"-1.035,40"'),
    ],
    ids=["buy-with-money-in", "sell-with-money-out", "zero-local-value"],
)
def test_a_local_value_whose_sign_does_not_match_the_quantity_is_a_row_error(fields: str) -> None:
    result = parser.parse(row(fields))

    assert result.rows == ()
    assert [e.line for e in result.errors] == [2]
    assert "local value" in result.errors[0].reason.lower()


def test_the_fingerprint_holds_the_amount_and_quantity_as_stored() -> None:
    precise = GOOD.replace(",10,", ',"10,0000004",').replace('"-1.035,40",EUR', '"-1.035,4012",EUR')
    result = parser.parse(row(precise))

    assert [r.fingerprint for r in result.rows] == [
        "degiro_import|2023-01-02|ZZTEST000004|buy|10|1035.4|1"
    ]


def test_an_autofx_row_has_the_fingerprint_of_the_same_row_without_autofx() -> None:
    lines = read("english_autofx.csv").splitlines()
    header = lines[0].replace("AutoFX Fee,", "")
    plain = lines[2].replace('"-0,83",', "")

    with_autofx = parser.parse(f"{lines[0]}\n{lines[2]}\n").rows
    without = parser.parse(f"{header}\n{plain}\n").rows

    assert [r.fees for r in with_autofx] == [eur("1.83")]
    assert [r.fingerprint for r in with_autofx] == [r.fingerprint for r in without]
