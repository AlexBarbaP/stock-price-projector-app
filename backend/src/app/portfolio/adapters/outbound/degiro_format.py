"""What DEGIRO's CSV exports share: separators, dates, numbers, the header.

One place for the DEGIRO Transactions parser (spec 05 ticket 06) and the Account statement
parser (ticket 07). DEGIRO writes dates as `dd-mm-yyyy`, decimals with a comma and thousands with
a dot (`1.035,40`), in Dutch or English headers.
"""

import csv
import dataclasses
import io
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.portfolio.application.ports.outbound.broker_statement_parser import ColumnCheck
from app.portfolio.domain.imports import (
    MAX_MAGNITUDE,
    IgnoredRow,
    ParsedRow,
    ParseResult,
    RowError,
    RowKind,
)
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.rounding import round_money, round_quantity

BOM = "﻿"

# ASCII digits only: `\d` would match other scripts' digits, which `Decimal` reads too.
_NUMBER = re.compile(r"-?(?:[0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+)(?:,[0-9]+)?")
_DATE = re.compile(r"[0-9]{2}-[0-9]{2}-[0-9]{4}")


class BadValueError(ValueError):
    """A cell that cannot be read; the message is the reason for the Row error."""


def parse_number(text: str, what: str) -> Decimal:
    """A DEGIRO number straight from text to Decimal: optional minus, optional dot thousands,
    optional comma decimals. Exponents, NaN, Infinity and absurd sizes are refused."""
    cleaned = text.strip()
    if not _NUMBER.fullmatch(cleaned):
        raise BadValueError(f"{what} is not a number: {text!r}.")
    value = Decimal(cleaned.replace(".", "").replace(",", "."))
    if value.copy_abs() >= MAX_MAGNITUDE:
        raise BadValueError(f"{what} is too large: {text!r}.")
    return value


def parse_date(text: str, what: str = "The date") -> date:
    cleaned = text.strip()
    if not _DATE.fullmatch(cleaned):
        raise BadValueError(f"{what} is not a dd-mm-yyyy date: {text!r}.")
    try:
        return datetime.strptime(cleaned, "%d-%m-%Y").date()
    except ValueError:
        raise BadValueError(f"{what} is not a real date: {text!r}.") from None


def strip_bom(content: str) -> str:
    return content.removeprefix(BOM)


def normalise_header(name: str) -> str:
    return " ".join(name.strip().lower().split())


def read_records(content: str) -> list[tuple[int, list[str]]]:
    """The file's CSV records with the 1-based file line each starts on (header included), blank
    lines dropped. Raises `csv.Error` on a malformed file."""
    reader = csv.reader(io.StringIO(strip_bom(content), newline=""), strict=True)
    records: list[tuple[int, list[str]]] = []
    start = 1
    for fields in reader:
        if fields:
            records.append((start, fields))
        start = reader.line_num + 1
    return records


def join_continuations(
    records: list[tuple[int, list[str]]], text_columns: Sequence[int]
) -> list[tuple[int, list[str]]]:
    """Fold DEGIRO's wrapped-text records into the record before them.

    DEGIRO splits a long Product (or Description) onto a second CSV record whose other cells are
    all empty. Such a record (as many fields as the header, something in `text_columns`,
    nothing elsewhere) is appended, with one space, to the same columns of the previous record,
    which keeps its line. The header (first record) is never extended, and a continuation
    with no data record before it stays as it is, so the parser reports it."""
    width = len(records[0][1]) if records else 0
    joined: list[tuple[int, list[str]]] = []
    for position, (line, fields) in enumerate(records):
        if position > 1 and _is_continuation(fields, text_columns, width):
            previous = joined[-1][1]
            for column in text_columns:
                text = fields[column].strip()
                if text:
                    previous[column] = f"{previous[column].strip()} {text}".strip()
        else:
            joined.append((line, list(fields)))
    return joined


def _is_continuation(fields: list[str], text_columns: Sequence[int], width: int) -> bool:
    if len(fields) != width:
        return False
    filled = {i for i, cell in enumerate(fields) if cell.strip()}
    return bool(filled) and filled <= set(text_columns)


def header_columns(
    header: list[str], names: Mapping[str, str]
) -> tuple[dict[str, int], dict[str, int], list[str]]:
    """Read a header row against `names` (normalised header text to a canonical column key).

    Returns the column index of each known key, the index of the currency column that follows it
    (DEGIRO leaves that header empty), and the header texts that are neither known nor such a
    currency column."""
    index: dict[str, int] = {}
    currency: dict[str, int] = {}
    unknown: list[str] = []
    last: str | None = None
    for i, raw in enumerate(header):
        key = names.get(normalise_header(raw))
        if key is not None and key not in index:
            index[key] = i
            last = key
        elif not raw.strip() and last is not None and last not in currency:
            currency[last] = i
        else:
            unknown.append(raw.strip() or f"(column {i + 1})")
            last = None
    return index, currency, unknown


@dataclass(frozen=True, slots=True)
class Layout:
    """One DEGIRO export's columns: header text to column key, the keys a file must have, the
    keys that claim a file for this format, and the keys whose text DEGIRO wraps onto a
    continuation record."""

    names: Mapping[str, str]
    required: tuple[str, ...]
    claiming: tuple[str, ...]
    wrapped: tuple[str, ...]
    shown: Mapping[str, str]
    """Each claiming key as the English export writes its header."""


class Header:
    """A header row read against a `Layout`."""

    def __init__(self, fields: list[str], layout: Layout) -> None:
        self.index, self.currency, self.unknown = header_columns(fields, layout.names)
        self._required = layout.required

    @property
    def width(self) -> int:
        return len(self.unknown) + len(self.index) + len(self.currency)

    def problems(self) -> list[str]:
        problems = [f"Unknown column {name!r}." for name in self.unknown]
        problems.extend(
            f"The {key.replace('_', ' ')} column is missing."
            for key in self._required
            if key not in self.index
        )
        return problems

    def cell(self, fields: Sequence[str], key: str) -> str:
        return fields[self.index[key]].strip() if key in self.index else ""

    def check_width(self, fields: Sequence[str]) -> None:
        if len(fields) != self.width:
            raise BadValueError(f"The row has {len(fields)} fields, the header has more or fewer.")


type RowOutcome = ParsedRow | IgnoredRow | RowError
type RowReader = Callable[[int, Sequence[str]], RowOutcome]
"""Reads one data record (its file line and fields) into its outcome. A Parsed row carries its
fingerprint base (`fingerprint_base`); `parse_file` adds the ordinal. May raise `BadValueError`
or `InvalidValueError`, which become a Row error on the line."""


def detect_file(content: str, layout: Layout) -> bool:
    """Whether the file's first record names every claiming column of `layout`."""
    try:
        records = read_records(content)
    except csv.Error, ValueError:
        return False
    if not records:
        return False
    return all(key in Header(records[0][1], layout).index for key in layout.claiming)


def check_columns(content: str, layout: Layout) -> ColumnCheck:
    """The claiming columns of `layout` the file's first record lacks; all when unreadable."""
    looked_for = tuple(layout.shown[key] for key in layout.claiming)
    try:
        records = read_records(content)
    except csv.Error, ValueError:
        return ColumnCheck(looked_for, looked_for)
    found = Header(records[0][1], layout).index if records else {}
    missing = tuple(layout.shown[key] for key in layout.claiming if key not in found)
    return ColumnCheck(looked_for, missing)


def parse_file(
    content: str,
    layout: Layout,
    reader_for: Callable[[Header], RowReader],
    header_problems: Callable[[Header], list[str]] = Header.problems,
) -> ParseResult:
    """The loop both DEGIRO parsers share: read the CSV, check the header, fold continuation
    records, read each data record with the reader `reader_for` makes for this file, and number
    identical Parsed rows. Never raises."""
    try:
        records = read_records(content)
    except (csv.Error, ValueError) as e:
        return ParseResult((), (), (RowError(1, f"The file is not readable CSV: {e}"),))
    if not records:
        return ParseResult((), (), (RowError(1, "The file is empty."),))
    header = Header(records[0][1], layout)
    problems = header_problems(header)
    if problems:
        return ParseResult((), (), tuple(RowError(1, p) for p in problems))
    read = reader_for(header)
    wrapped = tuple(header.index[k] for k in layout.wrapped if k in header.index)
    rows: list[ParsedRow] = []
    ignored: list[IgnoredRow] = []
    errors: list[RowError] = []
    seen: dict[str, int] = {}
    for line, fields in join_continuations(records, wrapped)[1:]:
        try:
            outcome = read(line, fields)
        except (BadValueError, InvalidValueError) as e:
            outcome = RowError(line, str(e))
        if isinstance(outcome, RowError):
            errors.append(outcome)
        elif isinstance(outcome, IgnoredRow):
            ignored.append(outcome)
        else:
            rows.append(_numbered(outcome, seen))
    return ParseResult(tuple(rows), tuple(ignored), tuple(errors))


def _numbered(row: ParsedRow, seen: dict[str, int]) -> ParsedRow:
    """The row with the ordinal of its fingerprint base among the file's Parsed rows so far
    (Grill Decision 6). Only rows that passed the Parsed row rules take an ordinal."""
    seen[row.fingerprint] = seen.get(row.fingerprint, 0) + 1
    return dataclasses.replace(row, fingerprint=f"{row.fingerprint}|{seen[row.fingerprint]}")


def fingerprint_base(
    source: TransactionSource,
    trade_date: date,
    isin: str,
    kind: RowKind,
    quantity: Decimal | None,
    amount: Decimal,
) -> str:
    """`source|date|ISIN|kind|quantity|amount`, the Row fingerprint without its ordinal. The
    quantity and amount are rounded as they are stored (ADR 0004), so a re-export that writes
    fewer or more digits of one row gives the same fingerprint."""
    shown = "" if quantity is None else _plain(round_quantity(quantity))
    money = _plain(round_money(amount))
    return f"{source.value}|{trade_date.isoformat()}|{isin}|{kind.value}|{shown}|{money}"


def _plain(value: Decimal) -> str:
    """The number without trailing zeros or an exponent: 1035.40 and 1035.4 read the same."""
    return format(value.normalize(), "f")
