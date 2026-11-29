"""The IBKR Flex Query CSV parser (spec 05 ticket 08), on synthetic fixtures written from IBKR's
documented layout. A real anonymised sample validates it later (ticket 09)."""

from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.portfolio.adapters.outbound.ibkr_flex_parser import IbkrFlexParser
from app.portfolio.domain.imports import (
    IgnoredRow,
    ImportFormat,
    ParsedProduct,
    ParsedRow,
    RowError,
    RowKind,
)
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money

FIXTURES = Path(__file__).parent / "fixtures" / "broker_exports" / "synthetic" / "ibkr" / "flex"
EUR = Currency("EUR")
USD = Currency("USD")
IWDA = ParsedProduct("ISHARES CORE MSCI WORLD UCITS ETF", ISIN("IE00B4L5Y983"), "AEB", EUR)

TRADES = (
    '"ClientAccountID","CurrencyPrimary","AssetClass","Symbol","Description","ISIN",'
    '"ListingExchange","TransactionID","TradeDate","Buy/Sell","Quantity","TradePrice",'
    '"IBCommission","IBCommissionCurrency"'
)
CASH = (
    '"ClientAccountID","CurrencyPrimary","AssetClass","Symbol","Description","ISIN",'
    '"ListingExchange","TransactionID","Date/Time","Amount","Type"'
)


def trade(
    tid: str = "1",
    side: str = "BUY",
    qty: str = "10",
    price: str = "78.1234",
    fee: str = "-1.25",
    ccy: str = "EUR",
    day: str = "20260310",
    isin: str = "IE00B4L5Y983",
    asset: str = "STK",
) -> str:
    return (
        f'"U0000001","{ccy}","{asset}","IWDA","ISHARES CORE MSCI WORLD UCITS ETF","{isin}","AEB",'
        f'"{tid}","{day}","{side}","{qty}","{price}","{fee}","{ccy}"'
    )


def cash(
    tid: str = "9",
    amount: str = "12.34",
    kind: str = "Dividends",
    isin: str = "IE00B4L5Y983",
    exchange: str = "AEB",
    day: str = "20260320",
) -> str:
    return (
        f'"U0000001","EUR","STK","IWDA","A CASH ROW","{isin}","{exchange}","{tid}",'
        f'"{day}","{amount}","{kind}"'
    )


def parse(*lines: str):
    return IbkrFlexParser().parse("\n".join(lines) + "\n")


def only_error(*lines: str) -> RowError:
    result = parse(*lines)
    assert not result.rows
    assert len(result.errors) == 1, result.errors
    return result.errors[0]


def test_sample_rows_ignored_and_errors_equal_the_values_typed_from_the_file() -> None:
    result = IbkrFlexParser().parse((FIXTURES / "sample.csv").read_text())
    src = TransactionSource.IBKR_IMPORT

    assert result.errors == ()
    assert result.rows == (
        ParsedRow(
            RowKind.BUY, date(2026, 3, 10), IWDA, Decimal("10"), Money(Decimal("78.1234"), EUR),
            Money(Decimal("781.2340"), EUR), Money(Decimal("1.25"), EUR), "1000000001", src, 3,
        ),
        ParsedRow(
            RowKind.SELL, date(2026, 6, 15), IWDA, Decimal("4"), Money(Decimal("80.5"), EUR),
            Money(Decimal("322.0"), EUR), Money(Decimal("1"), EUR), "1000000002", src, 4,
        ),
        ParsedRow(
            RowKind.BUY, date(2026, 7, 1),
            ParsedProduct("APPLE INC", ISIN("US0378331005"), "NASDAQ", USD), Decimal("3"),
            Money(Decimal("190.5"), USD), Money(Decimal("571.5"), USD), Money(Decimal("1"), USD),
            "1000000003", src, 5,
        ),
        ParsedRow(
            RowKind.DIVIDEND, date(2026, 3, 20), replace(IWDA, name="IWDA"), None, None,
            Money(Decimal("12.34"), EUR),
            Money(Decimal("0"), EUR), "2000000001", src, 8,
        ),
        ParsedRow(
            RowKind.FEE, date(2026, 3, 31), None, None, None, Money(Decimal("5"), EUR),
            Money(Decimal("0"), EUR), "2000000002", src, 9,
        ),
    )  # fmt: skip
    assert [(i.line, i.reason.split(":")[0]) for i in result.ignored] == [
        (10, "Deposits/Withdrawals"),
        (11, "Broker Interest Received"),
        (12, "Withholding Tax"),
    ]
    assert all(isinstance(i, IgnoredRow) and i.reason for i in result.ignored)


def test_format_is_ibkr_flex() -> None:
    assert IbkrFlexParser().format is ImportFormat.IBKR_FLEX


def test_detect_claims_the_sample_with_or_without_a_bom() -> None:
    text = (FIXTURES / "sample.csv").read_text()
    assert IbkrFlexParser().detect(text)
    assert IbkrFlexParser().detect("﻿" + text)
    assert len(IbkrFlexParser().parse("﻿" + text).rows) == 5


@pytest.mark.parametrize(
    "content",
    [
        "",
        "\n\n",
        "Fecha,Hora,Producto,ISIN,Bolsa de referencia,Centro de ejecución,Número,Precio\n",
        "Date,Time,Product,ISIN,Reference exchange,Venue,Quantity,Price,,Local value\n",
        'Statement,Header,Field Name,Field Value\nStatement,Data,BrokerName,"Interactive Brokers"\n'
        "Trades,Header,DataDiscriminator,Asset Category,Currency,Symbol,Date/Time,Quantity\n",
        "not a csv \x00 \xff at all",
    ],
)
def test_detect_refuses_other_files(content: str) -> None:
    assert not IbkrFlexParser().detect(content)


def test_empty_file_is_one_row_error() -> None:
    assert IbkrFlexParser().parse("").errors == (RowError(1, "The file is empty.", ""),)


def test_activity_statement_parses_to_an_error_not_a_raise() -> None:
    result = IbkrFlexParser().parse("Statement,Header,Field Name\nStatement,Data,X\n")
    assert not result.rows
    assert result.errors


def test_header_only_is_no_rows_and_no_errors() -> None:
    for header in (TRADES, CASH):
        result = parse(header)
        assert (result.rows, result.ignored, result.errors) == ((), (), ())
        assert IbkrFlexParser().detect(header + "\n")


def test_fingerprint_is_the_transaction_id_and_source_is_ibkr() -> None:
    row = parse(TRADES, trade(tid="777")).rows[0]
    assert (row.fingerprint, row.source) == ("777", TransactionSource.IBKR_IMPORT)


def test_repeated_section_headers_are_handled() -> None:
    result = parse(TRADES, trade("1"), CASH, cash("2"), TRADES, trade("3"), CASH, cash("4"))
    assert [r.fingerprint for r in result.rows] == ["1", "2", "3", "4"]
    assert [r.line for r in result.rows] == [2, 4, 6, 8]


def test_non_eur_trade_is_parsed() -> None:
    row = parse(TRADES, trade(ccy="USD")).rows[0]
    assert row.product is not None and row.product.currency == USD
    assert row.price == Money(Decimal("78.1234"), USD)


def test_duplicate_transaction_id_in_the_file_is_a_row_error() -> None:
    result = parse(TRADES, trade("5"), trade("5", qty="2"))
    assert [r.line for r in result.rows] == [2]
    assert [e.line for e in result.errors] == [3]
    assert "5" in result.errors[0].reason


def test_trade_id_repeated_in_the_cash_section_is_a_row_error() -> None:
    result = parse(TRADES, trade("5"), CASH, cash("5"))
    assert [e.line for e in result.errors] == [4]


def test_bad_decimal_is_a_row_error_on_its_line() -> None:
    error = only_error(TRADES, trade(price="12,5"))
    assert error.line == 2
    assert "TradePrice" in error.reason


@pytest.mark.parametrize("bad", ["NaN", "Infinity", "-Infinity", "1e999", "1E+400", "9" * 40, ""])
def test_non_finite_and_overflowing_numbers_are_row_errors(bad: str) -> None:
    assert only_error(TRADES, trade(qty=bad)).line == 2
    assert only_error(TRADES, trade(fee=bad)).line == 2
    assert only_error(CASH, cash(amount=bad)).line == 2


def test_a_trade_whose_amount_overflows_the_rounding_context_is_a_row_error() -> None:
    """Each number fits the 15-digit pattern, but quantity x price does not round to cents."""
    big = "9" * 15

    assert only_error(TRADES, trade(qty=big, price=big)).line == 2


def test_unknown_cash_type_is_a_row_error() -> None:
    error = only_error(CASH, cash(kind="Bond Coupon"))
    assert error.line == 2
    assert "Bond Coupon" in error.reason


def test_unknown_buy_sell_value_is_a_row_error() -> None:
    assert only_error(TRADES, trade(side="HOLD")).line == 2


def test_non_stock_asset_class_is_a_row_error() -> None:
    assert only_error(TRADES, trade(asset="OPT")).line == 2


def test_bad_isin_date_and_currency_are_row_errors() -> None:
    assert only_error(TRADES, trade(isin="IE00B4L5Y980")).line == 2
    assert only_error(TRADES, trade(day="31/12/2026")).line == 2
    assert only_error(TRADES, trade(ccy="ZZZ")).line == 2


def test_missing_required_column_is_an_error_on_the_header_and_no_rows() -> None:
    header = TRADES.replace('"TradePrice",', "")
    result = parse(header, trade().replace('"78.1234",', ""))
    assert not result.rows
    assert [e.line for e in result.errors] == [1]
    assert "TradePrice" in result.errors[0].reason


def test_unknown_column_is_a_row_error_on_the_header_but_rows_still_parse() -> None:
    result = parse(TRADES + ',"Surprise"', trade() + ',"x"')
    assert len(result.rows) == 1
    assert [e.line for e in result.errors] == [1]
    assert "Surprise" in result.errors[0].reason


def test_row_with_the_wrong_number_of_cells_is_a_row_error() -> None:
    assert only_error(TRADES, '"U0000001","EUR"').line == 2


def test_sign_convention_violations_are_row_errors() -> None:
    assert only_error(TRADES, trade(fee="1.25")).line == 2  # a commission refund
    assert only_error(TRADES, trade(qty="-10")).line == 2  # a buy of negative quantity
    assert only_error(TRADES, trade(side="SELL", qty="10")).line == 2  # a sell of positive quantity
    assert only_error(TRADES, trade(qty="0")).line == 2
    assert only_error(CASH, cash(amount="-12.34")).line == 2  # a negative dividend
    assert only_error(CASH, cash(kind="Other Fees", amount="5")).line == 2  # a fee refund


def test_dividend_without_isin_or_exchange_is_a_row_error() -> None:
    assert only_error(CASH, cash(isin="")).line == 2
    assert only_error(CASH, cash(exchange="")).line == 2


def test_commission_in_another_currency_is_a_row_error() -> None:
    line = trade().rsplit(",", 1)[0] + ',"USD"'
    assert only_error(TRADES, line).line == 2


def test_blank_lines_are_skipped_but_counted() -> None:
    result = parse(TRADES, "", trade("1"))
    assert [r.line for r in result.rows] == [3]


def test_line_counts_the_header_when_a_bof_line_comes_first() -> None:
    result = parse('"BOF","U0000001","Q"', TRADES, trade())
    assert result.rows[0].line == 3


def test_iso_dates_and_date_time_values_are_accepted() -> None:
    assert parse(TRADES, trade(day="2026-03-10")).rows[0].trade_date == date(2026, 3, 10)
    assert parse(CASH, cash(day="20260320;093000")).rows[0].trade_date == date(2026, 3, 20)


def test_market_exchange_maps_ibkr_codes_and_is_none_when_unknown_or_empty() -> None:
    parser = IbkrFlexParser()
    assert parser.market_exchange("AEB") == "XAMS"
    assert parser.market_exchange(" ibis ") == "XETR"
    assert parser.market_exchange("SBF") == "XPAR"
    assert parser.market_exchange("") is None
    assert parser.market_exchange("NOWHERE") is None


def test_trade_id_repeated_after_an_ignored_row_is_a_row_error() -> None:
    result = parse(CASH, cash("7", kind="Deposits/Withdrawals"), TRADES, trade("7"))
    assert result.rows == ()
    assert [e.line for e in result.errors] == [4]


def test_trade_id_repeated_after_a_row_error_is_a_row_error() -> None:
    result = parse(TRADES, trade("5", qty="abc"), trade("5"))
    assert result.rows == ()
    assert [e.line for e in result.errors] == [2, 3]
    assert "repeats" in result.errors[1].reason


def test_real_app_registers_all_three_broker_parsers() -> None:
    from app.platform.app_factory import create_app
    from app.platform.settings import Settings

    app = create_app(
        Settings(db_password="test", database_url="postgresql+asyncpg://x:y@127.0.0.1:1/z")
    )
    formats = {p.format for p in app.state.statement_parsers}
    assert {
        ImportFormat.DEGIRO_TRANSACTIONS,
        ImportFormat.DEGIRO_ACCOUNT,
        ImportFormat.IBKR_FLEX,
    } <= formats


def test_ibkr_error_reasons_do_not_start_with_the_line() -> None:
    result = parse(TRADES, trade("5"), trade("5", qty="2"))
    bad = parse(TRADES, trade(qty="0"))

    assert not result.errors[0].reason.startswith("Line")
    assert not bad.errors[0].reason.startswith("Line")


DEGIRO = Path(__file__).parent / "fixtures" / "broker_exports" / "degiro"


@pytest.mark.parametrize(
    "name", ["transactions/degiro-transactions.csv", "account/degiro-account.csv"]
)
def test_detect_refuses_the_real_degiro_fixtures(name: str) -> None:
    assert not IbkrFlexParser().detect((DEGIRO / name).read_text())


def test_a_positive_commission_is_a_clear_row_error_even_under_half_a_cent() -> None:
    for fee in ("1.25", "0.004", "0.001"):
        error = only_error(TRADES, trade(fee=fee))
        assert error.line == 2
        assert (
            error.reason
            == "IBCommission is positive; IBKR writes a commission as zero or negative."
        )


def test_a_positive_other_fee_is_a_clear_row_error() -> None:
    error = only_error(CASH, cash(kind="Other Fees", amount="5"))
    assert error.reason == "Other Fees Amount is positive; only a charge (negative) is read."


def test_an_other_fee_under_half_a_cent_is_a_clear_row_error() -> None:
    error = only_error(CASH, cash(kind="Other Fees", amount="-0.004"))
    assert error.reason == "Other Fees Amount rounds to zero cents."


def test_non_ascii_digits_are_not_numbers() -> None:
    assert only_error(TRADES, trade(qty="\u0661\u0660")).line == 2  # Arabic-Indic digits


BOUNDARIES = (
    '"BOF","U0000001","Q","1","20260101","20261231","20261231","20261231"',
    '"BOA","U0000001"',
    '"BOS","TRNT","Trades"',
    '"EOS","TRNT","1"',
    '"BOS","CTRN","Cash"',
    '"EOS","CTRN","1"',
    '"EOA","U0000001"',
    '"EOF","1"',
)


def test_boa_bos_eoa_lines_are_skipped_and_counted() -> None:
    lines = (
        BOUNDARIES[0], BOUNDARIES[1], BOUNDARIES[2], TRADES, trade("1"), BOUNDARIES[3],
        BOUNDARIES[4], CASH, cash("2"), BOUNDARIES[5], BOUNDARIES[6], BOUNDARIES[7],
    )  # fmt: skip
    result = parse(*lines)

    assert result.errors == ()
    assert [(r.fingerprint, r.line) for r in result.rows] == [("1", 5), ("2", 9)]
    assert IbkrFlexParser().detect("\n".join(lines) + "\n")


def test_detect_sees_the_header_after_bof_boa_and_bos() -> None:
    text = "\n".join((*BOUNDARIES[:3], TRADES)) + "\n"
    assert IbkrFlexParser().detect(text)
