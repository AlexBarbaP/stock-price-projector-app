"""Anonymise a broker CSV export so it can be committed as a test sample (spec 05, ticket 01).

    cd backend && uv run python -m tools.anonymise_export \\
        --format degiro-transactions|degiro-account|ibkr-flex \\
        --scale <decimal> --input <path> --output <path>

An owner tool, never imported by `src/app` and never run by an agent on real data. It names no
fixed folder: input and output are arguments. It keeps the header and every column, replaces
account numbers, order and transaction IDs, names, IBANs and e-mails with fake values
(equal in gives equal out, distinct in gives distinct out), multiplies quantities and money
amounts by `--scale` in decimal and leaves prices, rates and dates alone. The input's number
formatting, quoting, line endings and byte order mark are kept. After writing it scans the
output with the fake-identifier guard; if anything is flagged it deletes the output, names the
line and exits non-zero.
"""

import argparse
import decimal
import os
import re
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

from app.shared_kernel.currency import ACTIVE_CODES
from tests.guards.fake_identifiers import (
    EMAIL_PATTERN,
    FAKE_DOMAINS,
    FAKE_TLDS,
    IBAN_PATTERN,
    IBKR_ACCOUNT_PATTERN,
    iban_is_valid,
    load_allowlist,
    scan_text,
)

_BOM = b"\xef\xbb\xbf"


@dataclass(frozen=True)
class FormatSpec:
    decimal_sep: str
    thousands_sep: str
    id_columns: frozenset[str]  # normalised header names whose values are IDs
    account_columns: frozenset[str]
    name_columns: frozenset[str]
    scale_columns: frozenset[str]  # quantities and money amounts (never prices, rates, dates)
    safe_columns: frozenset[str]  # dates, prices, rates, symbols: kept as they are
    description_columns: frozenset[str] = frozenset()  # free text; a counterparty is replaced


_DEGIRO_SAFE = frozenset(
    {"date", "time", "valuedate", "product", "isin", "referenceexchange", "exchange", "venue"}
    | {"price", "exchangerate", "fx", "currency", "localvaluecurrency"}
)
_IBKR_SAFE = frozenset(
    {"tradedate", "datetime", "reportdate", "settledate", "tradetime", "orderdate", "ordertime"}
    | {"symbol", "underlyingsymbol", "isin", "cusip", "conid", "figi", "securityid", "currency"}
    | {"assetclass", "subcategory", "tradeprice", "closeprice", "fxratetobase", "buysell"}
    | {"exchange", "listingexchange", "multiplier", "openclose", "putcall", "strike", "expiry"}
    | {"ordertype", "code", "levelofdetail", "transactiontype", "type", "side", "issuer"}
    | {"availabilitydate", "positiondate", "reportingdate", "exchangerate"}
    | {"currencyprimary", "ibcommissioncurrency"}
)

FORMATS: dict[str, FormatSpec] = {
    "degiro-transactions": FormatSpec(
        decimal_sep=",",
        thousands_sep=".",
        id_columns=frozenset({"orderid"}),
        account_columns=frozenset(),
        name_columns=frozenset(),
        safe_columns=_DEGIRO_SAFE,
        scale_columns=frozenset(
            {
                "quantity",
                "localvalue",
                "valueeur",
                "transactionandorthirdpartyfeeseur",
                "transactioncosts",
                "autofxcosts",
                "autofxfee",
                "autofxkosten",
                "totaleur",
            }
        ),
    ),
    "degiro-account": FormatSpec(
        decimal_sep=",",
        thousands_sep=".",
        id_columns=frozenset({"orderid"}),
        account_columns=frozenset(),
        name_columns=frozenset(),
        scale_columns=frozenset({"change", "balance"}),
        safe_columns=_DEGIRO_SAFE,
        description_columns=frozenset({"description"}),
    ),
    "ibkr-flex": FormatSpec(
        decimal_sep=".",
        thousands_sep=",",
        id_columns=frozenset(
            {
                "tradeid",
                "transactionid",
                "iborderid",
                "ibexecid",
                "extexecid",
                "orderreference",
                "exchorderid",
                "brokerageorderid",
                "actionid",
            }
        ),
        account_columns=frozenset({"clientaccountid", "accountid", "acctid"}),
        name_columns=frozenset({"accountalias", "acctalias", "name", "fullname"}),
        safe_columns=_IBKR_SAFE,
        description_columns=frozenset({"description"}),
        scale_columns=frozenset(
            {
                "quantity",
                "proceeds",
                "trademoney",
                "ibcommission",
                "commission",
                "netcash",
                "costbasis",
                "cost",
                "fifopnlrealized",
                "mtmpnl",
                "fxpnl",
                "amount",
                "taxes",
                "accruedint",
            }
        ),
    ),
}

_MIN_HEADER_MATCHES = 2
_MAX_FAKE_ACCOUNTS = 9  # U0000001-U0000009 are the fake accounts on the fake-identifier allowlist
_MAX_IBAN_LEN = 34
_MIN_IBAN_LEN = 15


class AnonymiseError(Exception):
    """A refusal the owner can act on (bad path, existing output)."""


@dataclass(frozen=True)
class Cell:
    text: str
    quoted: bool


@dataclass(frozen=True)
class Record:
    cells: list[Cell]
    terminator: str


@dataclass
class State:
    """The fake values handed out so far in one run, so equal in gives equal out."""

    maps: dict[str, dict[str, str]] = field(default_factory=lambda: {})

    def fake(self, kind: str, value: str, make: Callable[[int], str]) -> str:
        table = self.maps.setdefault(kind, {})
        if value not in table:
            table[value] = make(len(table) + 1)
        return table[value]


def _quoted_cell(text: str, start: int) -> tuple[Cell, int]:
    """Read a quoted cell starting at its opening quote; return it and the index after it."""
    j = start + 1
    buf: list[str] = []
    while True:
        if j >= len(text):
            raise AnonymiseError("malformed CSV: a quoted cell is never closed")
        if text[j] == '"':
            if text[j + 1 : j + 2] != '"':
                break
            j += 1
        buf.append(text[j])
        j += 1
    return Cell("".join(buf), True), j + 1


def parse_records(text: str) -> list[Record]:
    """Split CSV text into records that remember each cell's quoting and the line terminator."""
    records: list[Record] = []
    cells: list[Cell] = []
    i, n = 0, len(text)
    while i < n:
        if text[i] == '"':
            cell, i = _quoted_cell(text, i)
            cells.append(cell)
        else:
            j = i
            while j < n and text[j] not in ',\r\n"':
                j += 1
            cells.append(Cell(text[i:j], False))
            i = j
        if i >= n:
            break
        if text[i] not in ",\r\n":
            line = text.count("\n", 0, i) + 1
            raise AnonymiseError(f"malformed CSV quoting near line {line}")
        if text[i] == ",":
            i += 1
            if i >= n:
                cells.append(Cell("", False))
            continue
        step = 2 if text.startswith("\r\n", i) else 1
        records.append(Record(cells, text[i : i + step]))
        cells = []
        i += step
    if cells:
        records.append(Record(cells, ""))
    return records


def _render_cell(cell: Cell) -> str:
    needs_quotes = cell.quoted or any(c in cell.text for c in ',"\r\n')
    return '"' + cell.text.replace('"', '""') + '"' if needs_quotes else cell.text


def render_records(records: list[Record]) -> str:
    return "".join(",".join(_render_cell(c) for c in r.cells) + r.terminator for r in records)


def normalise_header(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


_QUANTITY_COLUMNS = frozenset({"quantity"})
_QUANTITY_PLACES = 6  # share quantities (ADR 0004)


def scale_number(
    text: str, scale: Decimal, decimal_sep: str, thousands_sep: str, *, quantity: bool = False
) -> str:
    """Multiply a formatted number by `scale` in decimal, keeping its separators.

    A money amount keeps the source's decimals (half-even). A quantity stays exact, so
    amount = quantity x price still holds; it is rounded half-even to 6 dp only if longer.

    Text that is not a number in the given format (blank, words) is returned unchanged.
    """
    stripped = text.strip()
    parsed = _parse_number(stripped, decimal_sep, thousands_sep)
    if parsed is None:
        return text
    value, grouped = parsed
    with decimal.localcontext() as ctx:
        ctx.prec = 100
        result = value * scale
        # Keep the source's decimals (half-even); never turn a real amount into zero.
        places = max(-int(value.as_tuple().exponent), 0)
        if quantity:
            exact = max(-int(result.normalize().as_tuple().exponent), places, 0)
            places = min(exact, _QUANTITY_PLACES)
        kept = result.quantize(Decimal(1).scaleb(-places), rounding=decimal.ROUND_HALF_EVEN)
        if quantity or kept != 0 or result == 0:
            result = kept
    out = format(result, "f")
    sign = "-" if out.startswith("-") else ("+" if stripped.startswith("+") else "")
    integer, _, fraction = out.lstrip("-").partition(".")
    if grouped:
        integer = _group(integer, thousands_sep)
    scaled = sign + integer + (decimal_sep + fraction if fraction else "")
    return text.replace(stripped, scaled)


def _parse_number(text: str, decimal_sep: str, thousands_sep: str) -> tuple[Decimal, bool] | None:
    body = text[1:] if text[:1] in "+-" else text
    integer, sep, fraction = body.partition(decimal_sep)
    if (sep and not fraction.isdigit()) or decimal_sep in fraction:
        return None
    grouped = thousands_sep in integer
    if grouped and not sep:
        return None  # "1.500" could be 1500 or 1.5: refuse rather than guess
    if grouped:
        pattern = rf"\d{{1,3}}(?:{re.escape(thousands_sep)}\d{{3}})+"
        if not re.fullmatch(pattern, integer):
            return None
    elif not integer.isdigit():
        return None
    number = integer.replace(thousands_sep, "") + ("." + fraction if sep else "")
    return Decimal(("-" if text.startswith("-") else "") + number), grouped


def _group(integer: str, thousands_sep: str) -> str:
    head = len(integer) % 3 or 3
    parts = [integer[:head]] + [integer[i : i + 3] for i in range(head, len(integer), 3)]
    return thousands_sep.join(p for p in parts if p)


def _fake_id(n: int, like: str) -> str:
    if like.isdigit():
        return str(900_000_000 + n)
    return f"00000000-0000-4000-8000-{n:012d}"


def _fake_iban(n: int) -> str:
    candidate = n
    while True:
        iban = f"NL00FAKE{candidate:010d}"
        if not iban_is_valid(iban):
            return iban
        candidate += 1000


def _replace_email(match: re.Match[str], state: State) -> str:
    domain, tld = match.group(1).lower(), match.group(2).lower()
    if domain in FAKE_DOMAINS or tld in FAKE_TLDS:
        return match.group(0)
    return state.fake("email", match.group(0).lower(), lambda n: f"user{n}@example.com")


def _replace_iban(match: re.Match[str], state: State) -> str:
    """Replace a valid IBAN, even when the pattern swallowed up to three trailing characters."""
    candidate = match.group(0)
    for end in range(len(candidate), _MIN_IBAN_LEN - 1, -1):
        head = candidate[:end]
        if end <= _MAX_IBAN_LEN and iban_is_valid(head):
            fake = state.fake("iban", head.replace(" ", ""), _fake_iban)
            return fake + candidate[end:]
    return candidate


def _fake_account(n: int) -> str:
    if n > _MAX_FAKE_ACCOUNTS:
        raise AnonymiseError(
            f"more than {_MAX_FAKE_ACCOUNTS} distinct account numbers: only that many fake "
            "accounts are on the fake-identifier list; split the export or extend the list"
        )
    return f"U{n:07d}"


def _replace_in_text(text: str, state: State) -> str:
    """Replace e-mails, IBANs and IBKR account numbers wherever they appear in a value."""
    text = EMAIL_PATTERN.sub(lambda m: _replace_email(m, state), text)
    text = IBAN_PATTERN.sub(lambda m: _replace_iban(m, state), text)
    return IBKR_ACCOUNT_PATTERN.sub(
        lambda m: state.fake("account", m.group(0), _fake_account), text
    )


_COUNTERPARTY = re.compile(
    r"\b(?P<kw>from|to|by|van|naar|door|aan)\b\s+(?P<rest>\S.*)$", re.IGNORECASE | re.DOTALL
)


def _anonymise_description(text: str, state: State) -> str:
    """Keep the kind words; replace whatever follows from/to/by (a counterparty) with a fake."""
    text = _replace_in_text(text, state)
    match = _COUNTERPARTY.search(text)
    if not match:
        return text
    fake = state.fake("name", match.group("rest").strip(), lambda n: f"Fake Person {n}")
    return f"{text[: match.start('rest')]}{fake}"


def _anonymise_cell(
    cell: Cell, column: str, spec: FormatSpec, scale: Decimal, state: State, after: str = ""
) -> Cell | None:
    """The anonymised cell, or None when the column or value is not understood (refuse).

    A scale column may hold its currency (the amount then sits in the blank-header column
    beside it), and a blank-header column right after a scale column may hold the amount.
    """
    text = cell.text
    stripped = text.strip()
    if not stripped:
        return cell
    is_currency = stripped in ACTIVE_CODES
    amount_slot = column in spec.scale_columns or (column == "" and after in spec.scale_columns)
    if amount_slot and is_currency:
        new = text
    elif amount_slot:
        if _parse_number(stripped, spec.decimal_sep, spec.thousands_sep) is None:
            return None
        scaled_column = column if column in spec.scale_columns else after
        new = scale_number(
            text,
            scale,
            spec.decimal_sep,
            spec.thousands_sep,
            quantity=scaled_column in _QUANTITY_COLUMNS,
        )
    elif column in spec.account_columns:
        new = state.fake("account", text, _fake_account)
    elif column in spec.id_columns:
        new = state.fake("id", text, lambda n: _fake_id(n, text))
    elif column in spec.name_columns:
        new = state.fake("name", text, lambda n: f"Fake Person {n}")
    elif column in spec.description_columns:
        new = _anonymise_description(text, state)
    elif column in spec.safe_columns or (column == "" and is_currency):
        new = _replace_in_text(text, state)
    else:
        return None
    return Cell(new, cell.quoted)


def _is_header(record: Record, spec: FormatSpec, *, strict: bool) -> bool:
    """A header names at least two known columns; a later one (strict) names only known ones."""
    known = (
        spec.id_columns
        | spec.account_columns
        | spec.name_columns
        | spec.scale_columns
        | spec.safe_columns
        | spec.description_columns
    )
    names = {normalise_header(c.text) for c in record.cells if c.text.strip()}
    if strict and not names <= known:
        return False
    return len(names & known) >= _MIN_HEADER_MATCHES


def _is_blank(record: Record) -> bool:
    return all(not c.text.strip() for c in record.cells)


def _record_line_span(record: Record) -> int:
    return record.terminator.count("\n") + sum(c.text.count("\n") for c in record.cells)


def anonymise_text(text: str, fmt: str, scale: Decimal) -> str:
    """Anonymise CSV text; refuse (AnonymiseError) on anything not understood, never name values."""
    spec = FORMATS[fmt]
    state = State()
    header: list[str] | None = None
    out: list[Record] = []
    line = 1
    for record in parse_records(text):
        here, line = line, line + _record_line_span(record)
        if _is_blank(record):
            out.append(record)
        elif _is_header(record, spec, strict=header is not None):
            header = [normalise_header(c.text) for c in record.cells]
            out.append(record)
        else:
            out.append(_anonymise_record(record, header, here, spec, scale, state))
    if header is None and any(not _is_blank(r) for r in out):
        raise AnonymiseError("no header row was recognised for this format")
    return render_records(out)


def _anonymise_record(
    record: Record,
    header: list[str] | None,
    line: int,
    spec: FormatSpec,
    scale: Decimal,
    state: State,
) -> Record:
    if header is None:
        raise AnonymiseError(f"line {line}: a data row comes before any recognised header")
    if len(record.cells) != len(header):
        raise AnonymiseError(
            f"line {line}: {len(record.cells)} cells but the header has {len(header)}"
        )
    cells: list[Cell] = []
    previous = ["", *header[:-1]]
    for column, after, cell in zip(header, previous, record.cells, strict=True):
        new = _anonymise_cell(cell, column, spec, scale, state, after)
        if new is None:
            name = column or "(blank header)"
            raise AnonymiseError(
                f"line {line}: column {name!r} is not understood for this format; "
                "extend its column map in tools/anonymise_export.py"
            )
        cells.append(new)
    return Record(cells, record.terminator)


def _below_root(path: Path) -> set[str]:
    """Path parts without the root, and without the macOS temp prefix (root folder + var|tmp)."""
    parts = path.parts
    skip = 1
    if len(parts) > 2 and parts[1].lower() == "pri" + "vate" and parts[2].lower() in {"var", "tmp"}:
        skip = 3
    return {p.lower() for p in parts[skip:]}


def _check_output_path(output: Path) -> None:
    parts = _below_root(Path(os.path.abspath(output))) | _below_root(output.resolve())
    if not output.is_absolute():
        parts |= {p.lower() for p in output.parts}
    if "pri" + "vate" in parts:
        raise AnonymiseError(f"refusing an output path inside a private folder: {output}")
    if output.exists():
        raise AnonymiseError(f"output file exists, refusing to overwrite: {output}")


def anonymise_file(input_path: Path, output_path: Path, fmt: str, scale: Decimal) -> None:
    _check_output_path(output_path)
    raw = input_path.read_bytes()
    has_bom = raw.startswith(_BOM)
    text = raw[len(_BOM) :].decode("utf-8") if has_bom else raw.decode("utf-8")
    result = anonymise_text(text, fmt, scale).encode("utf-8")
    try:
        with output_path.open("xb") as handle:
            handle.write((_BOM if has_bom else b"") + result)
    except OSError as error:
        raise AnonymiseError(f"cannot write {output_path}: {error.strerror}") from error


def scan_output(output_path: Path) -> list[tuple[int, str]]:
    """Run the fake-identifier scan on the output; return (line, kind) for anything flagged."""
    allowed = load_allowlist()
    text = output_path.read_text(encoding="utf-8-sig")
    return [
        (line, kind)
        for line, kind, value in scan_text(text)
        if value.replace(" ", "").lower() not in allowed
    ]


def _scale_argument(raw: str) -> Decimal:
    try:
        value = Decimal(raw)
    except decimal.InvalidOperation as error:
        raise argparse.ArgumentTypeError(f"not a decimal number: {raw!r}") from error
    if not value.is_finite() or value <= 0:
        raise argparse.ArgumentTypeError("the scale must be a finite number above zero")
    return value


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="anonymise_export", description=(__doc__ or "").split("\n")[0]
    )
    parser.add_argument("--format", required=True, choices=sorted(FORMATS))
    parser.add_argument("--scale", required=True, type=_scale_argument)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        anonymise_file(args.input, args.output, args.format, args.scale)
    except (AnonymiseError, OSError, UnicodeDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    flagged = scan_output(args.output)
    if flagged:
        args.output.unlink()
        for line, kind in flagged:
            message = f"error: output line {line} still holds a {kind}; output removed"
            print(message, file=sys.stderr)
        return 1
    print(f"wrote {args.output}; check it by eye before handing it over")
    return 0


if __name__ == "__main__":
    sys.exit(main())
