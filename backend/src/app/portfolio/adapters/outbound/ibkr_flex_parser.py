"""`ibkr-flex`: the IBKR Flex Query CSV parser (spec 05, ticket 08), behind `BrokerStatementParser`.

Layout it reads (IBKR's documented Flex Query CSV with section headers):

- Optional `BOF`, `BOA`, `BOS`, `EOS`, `EOA` and `EOF` lines (first cell) are skipped, and so are
  blank lines.
- A section starts with a header row (it has a `TransactionID` column) and runs to the next header
  row. A header with `Buy/Sell` is a Trades section; one with `Type` is a Cash Transactions
  section. Headers can repeat.
- Trades: BUY or SELL rows. `IBCommission` is the fee (IBKR writes it negative); a SELL's
  `Quantity` is negative. TransactionID is the fingerprint.
- Cash Transactions: `Dividends` and `Other Fees` are rows; deposits, withdrawals, interest and
  withholding tax are ignored rows with a reason; any other type is a row error.
- Strict (S7): a missing required column, an unknown column, a bad number, date, ISIN or currency,
  an unknown kind, a short or long row and a repeated TransactionID are row errors.

Amounts go from text to `Decimal`; there is no float. Only plain decimals are accepted, so NaN,
Infinity and exponents that overflow are row errors here, before `read_row` sees them.
"""

import csv
import io
import re
from collections.abc import Iterator
from datetime import date, datetime
from decimal import Decimal
from typing import Final

from app.portfolio.application.ports.outbound.broker_statement_parser import ColumnCheck
from app.portfolio.domain.imports import (
    IgnoredRow,
    ImportFormat,
    ParsedProduct,
    ParsedRow,
    ParseResult,
    RowError,
    RowKind,
    file_lines,
    line_at,
    read_row,
)
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money
from app.shared_kernel.rounding import round_money

_BOUNDARY_LINES: Final = frozenset({"BOF", "BOA", "BOS", "EOS", "EOA", "EOF"})
_NUMBER: Final = re.compile(r"[+-]?[0-9]{1,15}(\.[0-9]{1,10})?")

_TRADE_REQUIRED: Final = (
    "CurrencyPrimary",
    "Description",
    "ISIN",
    "ListingExchange",
    "TransactionID",
    "TradeDate",
    "Buy/Sell",
    "Quantity",
    "TradePrice",
    "IBCommission",
)
_CLAIMING: Final = ("TransactionID", "Buy/Sell")
"""The Trades header columns that claim a file for this format."""
_TRADE_OPTIONAL: Final = (
    "ClientAccountID",
    "AssetClass",
    "Symbol",
    "Conid",
    "Proceeds",
    "NetCash",
    "IBCommissionCurrency",
)
_CASH_REQUIRED: Final = (
    "CurrencyPrimary",
    "Description",
    "TransactionID",
    "Date/Time",
    "Amount",
    "Type",
)
_CASH_OPTIONAL: Final = (
    "ClientAccountID",
    "AssetClass",
    "Symbol",
    "Conid",
    "ISIN",
    "ListingExchange",
)

_IGNORED_TYPES: Final = {
    "Deposits/Withdrawals": "not a wallet transaction",
    "Broker Interest Received": "interest is not a wallet transaction",
    "Broker Interest Paid": "interest is not a wallet transaction",
    "Withholding Tax": "tax is not a wallet transaction",
}

# IBKR listing exchange codes to ISO 10383 MICs (what Market Data stores). Unlisted codes (the US
# ones among them) are unknown here.
_EXCHANGES: Final = {
    "AEB": "XAMS",
    "SBF": "XPAR",
    "IBIS": "XETR",
    "IBIS2": "XETR",
    "FWB": "XFRA",
    "FWB2": "XFRA",
    "SWB": "XSTU",
    "EBS": "XSWX",
    "SWX": "XSWX",
    "LSE": "XLON",
    "LSEETF": "XLON",
    "BVME": "XMIL",
    "BVME.ETF": "XMIL",
    "BM": "XMAD",
    "BVL": "XLIS",
    "ENEXT.BE": "XBRU",
    "ISED": "XDUB",
    "HEX": "XHEL",
    "CPH": "XCSE",
    "SFB": "XSTO",
    "OSE": "XOSL",
    "VSE": "XWBO",
}

_SOURCE: Final = TransactionSource.IBKR_IMPORT


class _BadRowError(Exception):
    """A row that cannot be read; the message is the Row error's reason."""


def _decimal(cells: dict[str, str], column: str) -> Decimal:
    text = cells[column].strip()
    if not _NUMBER.fullmatch(text):
        raise _BadRowError(f"{column} is not a plain decimal number.")
    return Decimal(text)


def _date(cells: dict[str, str], column: str) -> date:
    text = re.split(r"[;, T]", cells[column].strip(), maxsplit=1)[0]
    for pattern in ("%Y%m%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(text, pattern).date()
        except ValueError:
            continue
    raise _BadRowError(f"{column} is not a date (yyyyMMdd or yyyy-MM-dd).")


def _currency(cells: dict[str, str]) -> Currency:
    try:
        return Currency(cells["CurrencyPrimary"].strip())
    except InvalidValueError as e:
        raise _BadRowError("CurrencyPrimary is not a currency code.") from e


def _product(
    cells: dict[str, str], currency: Currency, *, by_symbol: bool = False
) -> ParsedProduct:
    """A cash row's Description is event text, so a dividend's product is named by its Symbol."""
    isin = cells.get("ISIN", "").strip()
    exchange = cells.get("ListingExchange", "").strip()
    name = (cells.get("Symbol", "").strip() if by_symbol else "") or cells["Description"].strip()
    if not isin or not exchange or not name:
        raise _BadRowError("A product needs Description, ISIN and ListingExchange.")
    try:
        checked = ISIN(isin)
    except InvalidValueError as e:
        raise _BadRowError("ISIN is not valid.") from e
    return ParsedProduct(name, checked, exchange, currency)


class _Section:
    """One header row: its kind and where each column is."""

    def __init__(self, header: list[str]) -> None:
        self.trades = "Buy/Sell" in header
        self.cash = not self.trades and "Type" in header
        self.header = header

    @property
    def recognised(self) -> bool:
        return self.trades or self.cash

    def problems(self) -> list[str]:
        required, optional = (
            (_TRADE_REQUIRED, _TRADE_OPTIONAL) if self.trades else (_CASH_REQUIRED, _CASH_OPTIONAL)
        )
        missing = [c for c in required if c not in self.header]
        unknown = [c for c in self.header if c not in required and c not in optional]
        return [f"Missing column: {c}." for c in missing] + [
            f"Unknown column: {c}." for c in unknown
        ]

    def complete(self) -> bool:
        required = _TRADE_REQUIRED if self.trades else _CASH_REQUIRED
        return all(c in self.header for c in required)


class IbkrFlexParser:
    @property
    def format(self) -> ImportFormat:
        return ImportFormat.IBKR_FLEX

    def detect(self, content: str) -> bool:
        try:
            for _, row in _rows(content):
                if _is_header(row):
                    return _Section(row).recognised
                if not _is_boundary(row):
                    return False
        except csv.Error, ValueError:
            return False
        return False

    def check_columns(self, content: str) -> ColumnCheck:
        """A Trades header is looked for: `TransactionID` and `Buy/Sell` in the first row that is
        not a boundary line (a Cash Transactions header, with `Type`, lacks nothing)."""
        try:
            first = next((row for _, row in _rows(content) if not _is_boundary(row)), list[str]())
        except csv.Error, ValueError:
            first = list[str]()
        if _is_header(first) and _Section(first).recognised:
            return ColumnCheck(_CLAIMING, ())
        return ColumnCheck(_CLAIMING, tuple(c for c in _CLAIMING if c not in first))

    def parse(self, content: str) -> ParseResult:
        state = _Parse()
        try:
            for line, row in _rows(content):
                state.take(line, row)
        except (csv.Error, ValueError) as e:
            state.errors.append(RowError(max(state.last_line, 1), f"The file cannot be read: {e}"))
        if not state.seen_any and not state.errors:
            state.errors.append(RowError(1, "The file is empty."))
        errors = _with_masked_raw(content, state.errors, state.accounts.values)
        return ParseResult(tuple(state.rows), tuple(state.ignored), errors)

    def market_exchange(self, broker_code: str) -> str | None:
        return _EXCHANGES.get(broker_code.strip().upper())


def _rows(content: str) -> Iterator[tuple[int, list[str]]]:
    """(file line from 1, cells) of every non-blank line; a leading BOM is dropped."""
    reader = csv.reader(io.StringIO(content.removeprefix("﻿")))
    previous = 0
    for row in reader:
        line = previous + 1
        previous = reader.line_num
        if row:
            yield line, [cell.strip() for cell in row]


ACCOUNT_MASK: Final = "****"
"""What replaces a broker account number in an unreadable row's raw line."""
_ACCOUNT_BOUNDARIES: Final = frozenset({"BOF", "BOA", "EOA"})
"""Boundary lines whose second cell is the account (IBKR writes it there)."""
_ACCOUNT_COLUMN: Final = "ClientAccountID"
_IBKR_ACCOUNT: Final = re.compile(r"\b(?:DU|[UFI])\d{7,8}\b")
"""An IBKR account number as text (live U, paper DU, advisor F and I): the backstop for one the
file never named in a column."""


def _with_masked_raw(
    content: str, errors: list[RowError], accounts: set[str]
) -> tuple[RowError, ...]:
    """Every Row error with its file line as `raw`; in `raw` and in the reason each account value
    of the file (as whole tokens, longest first) and anything shaped like an IBKR account number is
    replaced by `ACCOUNT_MASK`, so no account number is stored or returned."""
    if not errors:
        return ()
    lines = file_lines(content)
    ordered = sorted(accounts, key=len, reverse=True)
    out: list[RowError] = []
    for e in errors:
        raw = line_at(lines, e.line)
        out.append(
            RowError(
                e.line, _masked(e.reason, ordered), None if raw is None else _masked(raw, ordered)
            )
        )
    return tuple(out)


_MIN_ACCOUNT_LENGTH: Final = 5
"""A ClientAccountID cell shorter than this, or without a letter, is not taken for an account: on
a swapped-cells row it holds a TransactionID, a quantity or a code, and masking it everywhere
would garble the reasons and lines the owner reads."""


def _masked(raw: str, accounts: list[str]) -> str:
    for account in accounts:
        raw = _whole_token(account).sub(ACCOUNT_MASK, raw)
    return _IBKR_ACCOUNT.sub(ACCOUNT_MASK, raw)


def _whole_token(value: str) -> re.Pattern[str]:
    """`value` only where no letter, digit, `_` or `-` touches it; a `.` counts as a boundary
    unless it joins word characters (as in `78.1234`)."""
    return re.compile(rf"(?<![\w-])(?<!\w\.){re.escape(value)}(?![\w-])(?!\.\w)")


def _looks_like_account(value: str) -> bool:
    return len(value) >= _MIN_ACCOUNT_LENGTH and any(c.isalpha() for c in value)


class _Accounts:
    """The account values a file names: the cells under any ClientAccountID column (on a row as
    long as its header) and the account cell of each BOF, BOA and EOA line."""

    def __init__(self) -> None:
        self.values: set[str] = set()
        self._header: list[str] | None = None

    def take(self, row: list[str]) -> None:
        if row[0] in _ACCOUNT_BOUNDARIES:
            self._add(row[1] if len(row) > 1 else "")
        elif _ACCOUNT_COLUMN in row:
            self._header = row
        elif self._header is not None and len(row) == len(self._header):
            self._add(row[self._header.index(_ACCOUNT_COLUMN)])
        elif _is_header(row):
            self._header = None

    def _add(self, value: str) -> None:
        if _looks_like_account(value):
            self.values.add(value)


def _is_header(row: list[str]) -> bool:
    return "TransactionID" in row


def _is_boundary(row: list[str]) -> bool:
    return row[0] in _BOUNDARY_LINES


class _Parse:
    def __init__(self) -> None:
        self.rows: list[ParsedRow] = []
        self.ignored: list[IgnoredRow] = []
        self.errors: list[RowError] = []
        self.section: _Section | None = None
        self.ids: set[str] = set()
        self.seen_any = False
        self.last_line = 0
        self.accounts = _Accounts()

    def take(self, line: int, row: list[str]) -> None:
        self.seen_any = True
        self.last_line = line
        self.accounts.take(row)
        if _is_boundary(row):
            return
        if _is_header(row):
            self._start_section(line, row)
        elif self.section is None:
            self.errors.append(RowError(line, "Not a Flex Query section header."))
        elif self.section.complete():
            self._take_data(line, row, self.section)

    def _start_section(self, line: int, row: list[str]) -> None:
        section = _Section(row)
        self.section = section
        if not section.recognised:
            self.errors.append(RowError(line, "Not a Trades or Cash Transactions header."))
            return
        self.errors.extend(RowError(line, problem) for problem in section.problems())

    def _take_data(self, line: int, row: list[str], section: _Section) -> None:
        if len(row) != len(section.header):
            self.errors.append(
                RowError(line, f"Expected {len(section.header)} cells, got {len(row)}.")
            )
            return
        cells = dict(zip(section.header, row, strict=True))
        tid = cells.get("TransactionID", "").strip()
        if tid:
            if tid in self.ids:
                self.errors.append(RowError(line, f"TransactionID {tid} repeats."))
                return
            self.ids.add(tid)
        try:
            outcome = _trade(line, cells) if section.trades else _cash(line, cells)
        except _BadRowError as e:
            self.errors.append(RowError(line, str(e)))
            return
        if isinstance(outcome, IgnoredRow):
            self.ignored.append(outcome)
        elif isinstance(outcome, RowError):
            self.errors.append(outcome)
        else:
            self.rows.append(outcome)


def _transaction_id(cells: dict[str, str]) -> str:
    tid = cells["TransactionID"].strip()
    if not tid:
        raise _BadRowError("TransactionID is empty.")
    return tid


def _trade(line: int, cells: dict[str, str]) -> ParsedRow | RowError:
    if cells.get("AssetClass", "STK") not in ("STK", ""):
        raise _BadRowError(
            f"Asset class {cells['AssetClass']} is not supported (stocks and ETFs only)."
        )
    side = cells["Buy/Sell"].strip().upper()
    if side not in ("BUY", "SELL"):
        raise _BadRowError(f"Unknown Buy/Sell value: {cells['Buy/Sell']}.")
    currency = _currency(cells)
    commission_currency = cells.get("IBCommissionCurrency", "").strip()
    if commission_currency and commission_currency != currency.code:
        raise _BadRowError("IBCommission is not in the trade currency.")
    quantity, price, commission = (
        _decimal(cells, c) for c in ("Quantity", "TradePrice", "IBCommission")
    )
    if (side == "BUY") != (quantity > 0):
        raise _BadRowError("Quantity has the wrong sign for Buy/Sell (a sell is negative).")
    if commission > 0:
        raise _BadRowError(
            "IBCommission is positive; IBKR writes a commission as zero or negative."
        )
    quantity = quantity.copy_abs()
    return read_row(
        line=line,
        kind=RowKind.BUY if side == "BUY" else RowKind.SELL,
        trade_date=_date(cells, "TradeDate"),
        product=_product(cells, currency),
        quantity=quantity,
        price=Money(price, currency),
        amount=Money(quantity * price, currency),
        fees=Money(commission.copy_abs(), currency),
        fingerprint=_transaction_id(cells),
        source=_SOURCE,
    )


def _check_fee_amount(amount: Decimal) -> None:
    if amount > 0:
        raise _BadRowError("Other Fees Amount is positive; only a charge (negative) is read.")
    if round_money(amount) == 0:
        raise _BadRowError("Other Fees Amount rounds to zero cents.")


def _cash(line: int, cells: dict[str, str]) -> ParsedRow | IgnoredRow | RowError:
    kind = cells["Type"].strip()
    if kind in _IGNORED_TYPES:
        return IgnoredRow(line, f"{kind}: {_IGNORED_TYPES[kind]}")
    if kind not in ("Dividends", "Other Fees"):
        raise _BadRowError(f"Unknown transaction type: {kind}.")
    currency = _currency(cells)
    amount = _decimal(cells, "Amount")
    dividend = kind == "Dividends"
    if not dividend:
        _check_fee_amount(amount)
    return read_row(
        line=line,
        kind=RowKind.DIVIDEND if dividend else RowKind.FEE,
        trade_date=_date(cells, "Date/Time"),
        product=_product(cells, currency, by_symbol=True) if dividend else None,
        quantity=None,
        price=None,
        amount=Money(amount if dividend else -amount, currency),
        fees=Money(Decimal(0), currency),
        fingerprint=_transaction_id(cells),
        source=_SOURCE,
    )
