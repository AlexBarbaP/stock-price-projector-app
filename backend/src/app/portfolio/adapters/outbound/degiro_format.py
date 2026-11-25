"""What DEGIRO's CSV exports share: separators, dates, numbers, the header.

One place for the DEGIRO Transactions parser (spec 05 ticket 06) and the Account statement
parser (ticket 07). DEGIRO writes dates as `dd-mm-yyyy`, decimals with a comma and thousands with
a dot (`1.035,40`), in Dutch or English headers.
"""

import csv
import io
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal

BOM = "﻿"
MAX_MAGNITUDE = Decimal(10) ** 12
"""A number at or above this is refused: no real quantity or amount comes near it, and larger ones
would overflow the decimal context when rounded."""

_NUMBER = re.compile(r"-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?")
_DATE = re.compile(r"\d{2}-\d{2}-\d{4}")
_LINE_PREFIX = re.compile(r"Line \d+: ")


class BadValueError(ValueError):
    """A cell that cannot be read; the message is the reason for the Row error."""


def parse_number(text: str, what: str) -> Decimal:
    """A DEGIRO number straight from text to Decimal: optional minus, optional dot thousands,
    optional comma decimals. Exponents, NaN, Infinity and absurd sizes are refused."""
    cleaned = text.strip()
    if not _NUMBER.fullmatch(cleaned):
        raise BadValueError(f"{what} is not a number: {text!r}.")
    value = Decimal(cleaned.replace(".", "").replace(",", "."))
    if abs(value) >= MAX_MAGNITUDE:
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


def strip_line_prefix(message: str) -> str:
    """A reason without a leading `Line N: `; the Row error's `line` field carries the line."""
    return _LINE_PREFIX.sub("", message)


def join_continuations(
    records: list[tuple[int, list[str]]], text_columns: Sequence[int], width: int
) -> list[tuple[int, list[str]]]:
    """Fold DEGIRO's wrapped-text records into the record before them.

    DEGIRO splits a long Product (or Description) onto a second CSV record whose other cells are
    all empty. Such a record (`width` fields, something in `text_columns`, nothing elsewhere)
    is appended, with one space, to the same columns of the previous record, which keeps its
    line. The header (first record) is never extended, and a continuation with no data record
    before it stays as it is, so the parser reports it."""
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
