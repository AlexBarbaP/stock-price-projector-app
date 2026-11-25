"""What DEGIRO's CSV exports share: separators, dates, numbers, the header.

One place for the DEGIRO Transactions parser (spec 05 ticket 06) and the Account statement
parser (ticket 07). DEGIRO writes dates as `dd-mm-yyyy`, decimals with a comma and thousands with
a dot (`1.035,40`), in Dutch or English headers.
"""

import csv
import io
import re
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal

BOM = "﻿"
MAX_MAGNITUDE = Decimal(10) ** 12
"""A number at or above this is refused: no real quantity or amount comes near it, and larger ones
would overflow the decimal context when rounded."""

_NUMBER = re.compile(r"-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?")
_DATE = re.compile(r"\d{2}-\d{2}-\d{4}")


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
