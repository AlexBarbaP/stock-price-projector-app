# ruff: noqa: E501
"""The DEGIRO Account statement parser behind the `BrokerStatementParser` port (spec 05 ticket 07).

Seam (a): file text in, rows, ignored rows and row errors out. Expected values are typed by hand
from the synthetic fixtures in `fixtures/broker_exports/synthetic/degiro/account/` (no real sample
exists yet; ticket 09 validates the parser on real ones).
"""

from datetime import date
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest

from app.portfolio.adapters.outbound.degiro_account import DegiroAccountParser
from app.portfolio.adapters.outbound.degiro_transactions import DegiroTransactionsParser
from app.portfolio.adapters.outbound.ibkr_flex_parser import IbkrFlexParser
from app.portfolio.domain.imports import Import, ImportFormat, ParsedProduct, RowKind, RowStatus
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money
from tests.portfolio.import_builders import START

BROKER_EXPORTS = Path(__file__).parent / "fixtures/broker_exports/synthetic/degiro"
FIXTURES = BROKER_EXPORTS / "account"
IBKR_SAMPLE = BROKER_EXPORTS.parent / "ibkr/flex/sample.csv"
SPANISH_SAMPLE = BROKER_EXPORTS.parent.parent / "degiro" / "account" / "degiro-account.csv"
HEADER = "Date,Time,Value date,Product,ISIN,Description,FX,Change,,Balance,,Order Id"
EUR = Currency("EUR")
SRC = TransactionSource.DEGIRO_IMPORT
parser = DegiroAccountParser()
IMPORT_ID = UUID("00000000-0000-7000-8000-000000000017")
WORLD = ParsedProduct("SAMPLE WORLD ETF", ISIN("ZZTEST000004"), "", EUR)
US = ParsedProduct("SAMPLE US ETF", ISIN("ZZTEST000012"), "", EUR)


def read(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def row(fields: str) -> str:
    return f"{HEADER}\n{fields}\n"


def test_the_format_is_degiro_account() -> None:
    assert parser.format is ImportFormat.DEGIRO_ACCOUNT


def test_english_sample_rows_equal_hand_typed_values() -> None:
    result = parser.parse(read("english.csv"))

    assert result.errors == ()
    got = [
        (r.line, r.kind, r.trade_date, r.product, r.quantity, r.price, r.amount, r.fees, r.source)
        for r in result.rows
    ]
    assert got == [
        (
            5,
            RowKind.FEE,
            date(2023, 1, 15),
            None,
            None,
            None,
            Money(Decimal("2.50"), EUR),
            Money.zero(EUR),
            SRC,
        ),
        (
            6,
            RowKind.FEE,
            date(2023, 1, 20),
            WORLD,
            None,
            None,
            Money(Decimal("0.35"), EUR),
            Money.zero(EUR),
            SRC,
        ),
        (
            7,
            RowKind.DIVIDEND,
            date(2023, 2, 1),
            US,
            None,
            None,
            Money(Decimal("1234.56"), EUR),
            Money.zero(EUR),
            SRC,
        ),
    ]


def test_english_sample_ignored_rows_have_reasons() -> None:
    result = parser.parse(read("english.csv"))

    assert [i.line for i in result.ignored] == [2, 3, 4, 8, 9, 10, 11, 12, 13]
    reasons = {i.line: i.reason for i in result.ignored}
    assert "deposit" in reasons[2].lower()
    assert "Transactions" in reasons[3]
    assert "Transactions" in reasons[4]
    assert reasons[8] == "Withholding tax isn't modelled."
    assert "cash sweep" in reasons[9].lower()
    assert "currency" in reasons[10].lower()
    assert "currency" in reasons[11].lower()
    assert "interest" in reasons[12].lower()
    assert "withdrawal" in reasons[13].lower()


def test_dutch_sample() -> None:
    result = parser.parse(read("dutch.csv"))

    assert result.errors == ()
    assert [(r.line, r.kind, r.amount) for r in result.rows] == [
        (2, RowKind.FEE, Money(Decimal("2.50"), EUR)),
        (3, RowKind.DIVIDEND, Money(Decimal("1234.56"), EUR)),
    ]
    assert [i.line for i in result.ignored] == [4, 5, 6]


def test_fingerprints_are_source_date_isin_kind_quantity_amount_and_ordinal() -> None:
    result = parser.parse(read("english.csv"))

    assert [r.fingerprint for r in result.rows] == [
        "degiro_import|2023-01-15||fee||2.5|1",
        "degiro_import|2023-01-20|ZZTEST000004|fee||0.35|1",
        "degiro_import|2023-02-01|ZZTEST000012|dividend||1234.56|1",
    ]


def test_identical_rows_get_the_next_ordinal_and_two_parses_agree() -> None:
    text = read("identical_fees.csv")
    first = parser.parse(text)

    assert [r.fingerprint[-1] for r in first.rows] == ["1", "2"]
    assert first == parser.parse(text)


def test_detect_claims_both_header_languages() -> None:
    assert parser.detect(read("english.csv"))
    assert parser.detect(read("dutch.csv"))


def test_detect_refuses_transactions_samples_and_garbage() -> None:
    for name in ("english.csv", "dutch.csv"):
        assert not parser.detect((BROKER_EXPORTS / "transactions" / name).read_text("utf-8"))
    assert not parser.detect("")
    assert not parser.detect("a,b\n1,2\n")
    assert not parser.detect("\x00\x01")


def test_the_transactions_parser_refuses_the_account_sample() -> None:
    assert not DegiroTransactionsParser().detect(read("english.csv"))


@pytest.mark.parametrize("path", [FIXTURES / "english.csv", FIXTURES / "dutch.csv", SPANISH_SAMPLE])
def test_the_ibkr_parser_refuses_the_account_files(path: Path) -> None:
    assert not IbkrFlexParser().detect(path.read_text("utf-8"))


def test_an_empty_file_is_one_row_error() -> None:
    result = parser.parse("")
    assert (result.rows, result.ignored) == ((), ())
    assert [e.line for e in result.errors] == [1]


def test_a_header_only_file_has_nothing() -> None:
    result = parser.parse(HEADER + "\n")
    assert (result.rows, result.ignored, result.errors) == ((), (), ())


def test_a_byte_order_mark_is_tolerated() -> None:
    text = "﻿" + read("english.csv").replace("\n", "\r\n")
    assert parser.detect(text)
    assert len(parser.parse(text).rows) == 3


def test_a_missing_column_is_a_row_error_on_the_header_line() -> None:
    result = parser.parse("Date,Product,ISIN\n02-01-2023,,\n")
    assert result.rows == ()
    assert result.errors and all(e.line == 1 for e in result.errors)


def test_an_unknown_column_is_a_row_error() -> None:
    result = parser.parse(HEADER + ",Extra\n")
    assert any("Extra" in e.reason for e in result.errors)


@pytest.mark.parametrize(
    "fields",
    [
        '15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,EUR,"abc",EUR,"1,00",',
        '15-01-2023,07:00,15-01-2023,,,Mystery Adjustment,,EUR,"-2,50",EUR,"1,00",',
        '15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,EUR,"2,50",EUR,"1,00",',
        '15-01-2023,07:00,15-01-2023,,,Dividend,,EUR,"2,50",EUR,"1,00",',
        '15-01-2023,07:00,15-01-2023,SAMPLE US ETF,ZZTEST000012,Dividend,,EUR,"-2,50",EUR,"1,00",',
        '15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,EUR,"0,00",EUR,"1,00",',
        '15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,EUR,"0,001",EUR,"1,00",',
        '15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,EUR,"-NaN",EUR,"1,00",',
        '15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,EUR,"-2,50",EUR,"1,00"',
        '15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,EUR,"-2,50",EUR,"1,00",,',
        '32-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,EUR,"-2,50",EUR,"1,00",',
        '15-01-2023,07:00,15-01-2023,,BADISIN,DEGIRO Exchange Connection Fee,,EUR,"-2,50",EUR,"1,00",',
        '15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,,"-2,50",EUR,"1,00",',
        '15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange\x00Connection Fee,,EUR,"-2,50",EUR,"1,00",',
    ],
)
def test_a_bad_row_is_a_row_error_with_its_line_and_no_row(fields: str) -> None:
    result = parser.parse(row(fields))
    assert result.rows == ()
    assert result.ignored == ()
    assert [e.line for e in result.errors] == [2]


def test_a_dividend_without_a_product_is_a_row_error() -> None:
    result = parser.parse(row('15-01-2023,07:00,15-01-2023,,,Dividend,,EUR,"2,50",EUR,"1,00",'))
    assert [e.line for e in result.errors] == [2]


def test_a_bad_row_does_not_stop_the_good_rows_around_it() -> None:
    good = '15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,EUR,"-2,50",EUR,"1,00",'
    bad = '15-01-2023,07:00,15-01-2023,,,Mystery,,EUR,"-2,50",EUR,"1,00",'
    result = parser.parse(f"{HEADER}\n{good}\n{bad}\n{good}\n")
    assert [r.line for r in result.rows] == [2, 4]
    assert [e.line for e in result.errors] == [3]


def test_a_trade_linked_fee_is_ignored_not_double_counted() -> None:
    result = parser.parse(
        row(
            '03-01-2023,09:05,03-01-2023,SAMPLE WORLD ETF,ZZTEST000004,Transaction and/or third party fees,,EUR,"-1,00",EUR,"1,00",ID1'
        )
    )
    assert result.rows == ()
    assert [i.line for i in result.ignored] == [2]


def test_withholding_tax_is_ignored() -> None:
    result = parser.parse(
        row(
            '01-02-2023,08:00,01-02-2023,SAMPLE US ETF,ZZTEST000012,Dividend Tax,,USD,"-18,00",USD,"1,00",'
        )
    )
    assert result.rows == ()
    assert [i.reason for i in result.ignored] == ["Withholding tax isn't modelled."]


def test_the_amount_may_sit_in_the_change_column_with_the_currency_after_it() -> None:
    result = parser.parse(
        row('15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,"-2,50",EUR,"1,00",EUR,')
    )
    assert [r.amount for r in result.rows] == [Money(Decimal("2.50"), EUR)]


@pytest.mark.parametrize("code", ["", "XAM", "anything"])
def test_market_exchange_is_none_because_the_statement_has_no_exchange(code: str) -> None:
    assert parser.market_exchange(code) is None


def test_parse_never_raises_on_binary_garbage() -> None:
    parser.parse("\x00\x01\xff,\n" * 3)
    parser.parse('"unterminated\n')


def test_detect_refuses_the_ibkr_sample() -> None:
    assert not parser.detect(IBKR_SAMPLE.read_text("utf-8"))


def test_a_header_without_order_id_is_a_row_error_and_imports_no_fee() -> None:
    header = "Date,Time,Value date,Product,ISIN,Description,FX,Change,,Balance,"
    text = (
        f"{header}\n03-01-2023,09:05,03-01-2023,SAMPLE WORLD ETF,ZZTEST000004,"
        'Transaction and/or third party fees,,EUR,"-1,00",EUR,"463,60"\n'
    )

    result = parser.parse(text)

    assert result.rows == ()
    assert len(result.errors) == 1
    assert "order id" in result.errors[0].reason.lower()


@pytest.mark.parametrize(
    ("header", "description"),
    [
        (HEADER, "DEGIRO Withdrawal Fee"),  # "withdrawal" alone is ignored
        (
            "Datum,Tijd,Valutadatum,Product,ISIN,Omschrijving,FX,Mutatie,,Saldo,,Order Id",
            "DEGIRO Valutakosten",  # "valuta" alone is a currency conversion
        ),
    ],
    ids=["english", "dutch"],
)
def test_a_fee_word_wins_over_an_ignore_word_in_one_description(
    header: str, description: str
) -> None:
    text = f'{header}\n05-01-2023,07:00,05-01-2023,,,{description},,EUR,"-0,50",EUR,"10,00",\n'

    result = parser.parse(text)

    assert result.errors == ()
    assert [(r.kind, r.amount) for r in result.rows] == [(RowKind.FEE, Money(Decimal("0.50"), EUR))]
    assert result.ignored == ()


def test_error_reasons_do_not_start_with_the_line() -> None:
    result = parser.parse(
        row('15-01-2023,07:00,15-01-2023,,,Mystery Adjustment,,EUR,"-2,50",EUR,"1,00",')
    )

    assert not result.errors[0].reason.startswith("Line")


def test_a_continued_description_is_classified_on_its_joined_text() -> None:
    first = (
        '15-01-2023,07:00,15-01-2023,SAMPLE US ETF,ZZTEST000012,Dividend,,EUR,"2,50",EUR,"1,00",'
    )
    wrapped = ",,,,,Tax,,,,,,"
    result = parser.parse(f"{HEADER}\n{first}\n{wrapped}\n")

    assert result.rows == ()
    assert result.errors == ()
    assert [(i.line, i.reason) for i in result.ignored] == [(2, "Withholding tax isn't modelled.")]


def test_a_continued_product_is_joined() -> None:
    fee = '15-01-2023,07:00,15-01-2023,SAMPLE US,ZZTEST000012,Dividend,,EUR,"2,50",EUR,"1,00",'
    result = parser.parse(f"{HEADER}\n{fee}\n,,,ETF,,,,,,,,\n")

    assert result.errors == ()
    assert result.rows[0].product is not None
    assert result.rows[0].product.name == "SAMPLE US ETF"


def test_a_continuation_straight_after_the_header_is_a_row_error() -> None:
    first = parser.parse(f"{HEADER}\n,,,ETF,,,,,,,,\n")
    assert [e.line for e in first.errors] == [2]


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ('01-02-2023,08:00,01-02-2023,,,Ingreso,,EUR,"5,00",EUR,"1,00",', "A deposit"),
        (
            '01-02-2023,08:00,01-02-2023,,,Ingreso Cambio de Divisa,,EUR,"5,00",EUR,"1,00",',
            "A currency",
        ),
        (
            '01-02-2023,08:00,01-02-2023,,,Retirada Cambio de Divisa,,USD,"-5,00",USD,"1,00",',
            "A currency",
        ),
        (
            '01-02-2023,08:00,01-02-2023,,,"Transferir desde su Cuenta de Efectivo en flatexDEGIRO Bank: 2,5 EUR",,,,EUR,"1,00",',
            "A cash sweep",
        ),
        (
            '01-02-2023,08:00,01-02-2023,,,"Transferir a su Cuenta de Efectivo en flatexDEGIRO Bank: 2,5 EUR",,,,EUR,"1,00",',
            "A cash sweep",
        ),
        (
            '01-02-2023,08:00,01-02-2023,SAMPLE US ETF,ZZTEST000012,Retención del dividendo,,USD,"-1,60",USD,"1,00",',
            "Withholding tax isn't modelled.",
        ),
    ],
)
def test_spanish_descriptions_are_ignored_like_their_english_equivalents(
    fields: str, reason: str
) -> None:
    result = parser.parse(row(fields))

    assert result.errors == ()
    assert result.rows == ()
    assert [i.reason.startswith(reason) for i in result.ignored] == [True]


def test_a_spanish_connectivity_fee_is_an_account_level_fee() -> None:
    result = parser.parse(
        row(
            '23-02-2026,10:43,31-01-2026,,,Comisión de conectividad con el mercado 2026 (Xetra - XET),,EUR,"-0,3000",EUR,"0,0852",'
        )
    )

    assert result.errors == ()
    assert [(r.kind, r.product, r.amount) for r in result.rows] == [
        (RowKind.FEE, None, Money(Decimal("0.30"), EUR))
    ]


def test_a_spanish_dividend_in_euro_is_a_dividend() -> None:
    result = parser.parse(
        row(
            '01-02-2023,08:00,01-02-2023,SAMPLE WORLD ETF,ZZTEST000004,Dividendo,,EUR,"2,50",EUR,"1,00",'
        )
    )

    assert result.errors == ()
    assert [(r.kind, r.amount) for r in result.rows] == [
        (RowKind.DIVIDEND, Money(Decimal("2.50"), EUR))
    ]


@pytest.mark.parametrize("description", ["Dividend", "Dividendo"])
def test_a_dividend_in_another_currency_is_an_ignored_row_naming_the_currency(
    description: str,
) -> None:
    result = parser.parse(
        row(
            f'01-02-2023,08:00,01-02-2023,SAMPLE US ETF,ZZTEST000012,{description},,USD,"2,50",USD,"1,00",'
        )
    )

    assert result.errors == ()
    assert result.rows == ()
    assert [(i.line, i.reason) for i in result.ignored] == [
        (2, "Dividend in USD; the app handles EUR only")
    ]


def test_an_unknown_spanish_description_stays_a_row_error() -> None:
    result = parser.parse(
        row('01-02-2023,08:00,01-02-2023,,,Ajuste misterioso,,EUR,"5,00",EUR,"1,00",')
    )

    assert result.rows == ()
    assert [e.line for e in result.errors] == [2]


def test_the_spanish_sample_reads_eight_fees_and_ignores_the_rest() -> None:
    result = parser.parse(SPANISH_SAMPLE.read_text(encoding="utf-8"))

    # 278 data rows: the 8 "Comisión de conectividad" rows (all EUR 0.30) are fees; the rest is
    # ignored (trades and their costs by order ID, dividends in USD, cash movements, interest).
    assert result.errors == ()
    assert len(result.rows) == 8
    assert len(result.ignored) == 270
    assert {(r.kind, r.amount) for r in result.rows} == {(RowKind.FEE, Money(Decimal("0.30"), EUR))}


def test_the_fingerprint_holds_the_amount_as_stored() -> None:
    result = parser.parse(
        row(
            '15-01-2023,07:00,15-01-2023,,,DEGIRO Exchange Connection Fee,,EUR,"-2,5012",EUR,"1,00",'
        )
    )

    assert [r.fingerprint for r in result.rows] == ["degiro_import|2023-01-15||fee||2.5|1"]


def test_a_fee_with_a_product_name_but_no_isin_is_a_row_error() -> None:
    result = parser.parse(
        row(
            '20-01-2023,07:00,20-01-2023,SAMPLE WORLD ETF,,ADR/GDR Pass-Through Fee,,EUR,"-0,35",EUR,"1,00",'
        )
    )

    assert result.rows == ()
    assert [e.line for e in result.errors] == [2]
    assert "ISIN" in result.errors[0].reason


@pytest.mark.parametrize(
    "fields",
    [
        '01-02-2023,08:00,01-02-2023,SAMPLE US ETF,ZZTEST000013,Dividend,,USD,"2,50",USD,"1,00",',
        '01-02-2023,08:00,01-02-2023,SAMPLE US ETF,ZZTEST000012,Dividend,,USD,"-2,50",USD,"1,00",',
        '01-02-2023,08:00,01-02-2023,SAMPLE US ETF,,Dividendo,,USD,"2,50",USD,"1,00",',
    ],
    ids=["bad-isin", "negative", "no-product"],
)
def test_a_bad_dividend_in_another_currency_is_a_row_error_not_ignored(fields: str) -> None:
    result = parser.parse(row(fields))

    assert result.ignored == ()
    assert [e.line for e in result.errors] == [2]


@pytest.mark.parametrize("description", ["Coffee refund", "Feedback bonus", "Toffee costing"])
def test_a_fee_word_inside_another_word_does_not_make_a_fee(description: str) -> None:
    result = parser.parse(
        row(f'15-01-2023,07:00,15-01-2023,,,{description},,EUR,"-2,50",EUR,"1,00",')
    )

    assert result.rows == ()
    assert [e.line for e in result.errors] == [2]


def test_a_later_fee_in_another_currency_for_the_same_isin_blocks_confirm() -> None:
    eur_fee = '20-01-2023,07:00,20-01-2023,SAMPLE WORLD ETF,ZZTEST000004,ADR/GDR Pass-Through Fee,,EUR,"-0,35",EUR,"1,00",'
    usd_fee = eur_fee.replace("EUR", "USD").replace("20-01", "21-01")
    result = parser.parse(f"{HEADER}\n{eur_fee}\n{usd_fee}\n")
    an_import = Import.start(IMPORT_ID, ImportFormat.DEGIRO_ACCOUNT, result, START)

    assert result.errors == ()
    assert [r.product for r in result.rows] == [WORLD, WORLD]
    assert an_import.confirmability(START, [], [RowStatus.NEW] * 2).reasons == (
        "Line 3: amounts in USD; only EUR amounts can be imported.",
    )
