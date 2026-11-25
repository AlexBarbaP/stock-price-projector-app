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

from tests.guards.fake_identifiers import iban_is_valid, load_allowlist, scan_text

_BOM = b"\xef\xbb\xbf"


@dataclass(frozen=True)
class FormatSpec:
    decimal_sep: str
    thousands_sep: str
    id_columns: frozenset[str]  # normalised header names whose values are IDs
    account_columns: frozenset[str]
    name_columns: frozenset[str]
    scale_columns: frozenset[str]  # quantities and money amounts (never prices, rates, dates)


_DEGIRO_SEPARATORS = {"decimal_sep": ",", "thousands_sep": "."}

FORMATS: dict[str, FormatSpec] = {
    "degiro-transactions": FormatSpec(
        **_DEGIRO_SEPARATORS,
        id_columns=frozenset({"orderid"}),
        account_columns=frozenset(),
        name_columns=frozenset(),
        scale_columns=frozenset(
            {
                "quantity",
                "localvalue",
                "valueeur",
                "transactionandorthirdpartyfeeseur",
                "transactioncosts",
                "autofxcosts",
                "totaleur",
            }
        ),
    ),
    "degiro-account": FormatSpec(
        **_DEGIRO_SEPARATORS,
        id_columns=frozenset({"orderid"}),
        account_columns=frozenset(),
        name_columns=frozenset(),
        scale_columns=frozenset({"change", "balance"}),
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
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.([A-Za-z]{2,}))")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b")
_IBKR_ACCOUNT = re.compile(r"\bU\d{7,8}\b")
_FAKE_DOMAINS = {"example.com", "example.org", "example.net"}
_FAKE_TLDS = {"test", "invalid", "example", "localhost"}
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
    while j < len(text):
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


def scale_number(text: str, scale: Decimal, decimal_sep: str, thousands_sep: str) -> str:
    """Multiply a formatted number by `scale` in decimal, keeping its separators.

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
    if domain in _FAKE_DOMAINS or tld in _FAKE_TLDS:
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
    return f"U{n:07d}"


def _replace_in_text(text: str, state: State) -> str:
    """Replace e-mails, IBANs and IBKR account numbers wherever they appear in a value."""
    text = _EMAIL.sub(lambda m: _replace_email(m, state), text)
    text = _IBAN.sub(lambda m: _replace_iban(m, state), text)
    return _IBKR_ACCOUNT.sub(lambda m: state.fake("account", m.group(0), _fake_account), text)


def _anonymise_cell(
    cell: Cell, column: str, spec: FormatSpec, scale: Decimal, state: State
) -> Cell:
    text = cell.text
    if not text.strip():
        return cell
    if column in spec.scale_columns:
        new = scale_number(text, scale, spec.decimal_sep, spec.thousands_sep)
    elif column in spec.account_columns:
        new = state.fake("account", text, _fake_account)
    elif column in spec.id_columns:
        new = state.fake("id", text, lambda n: _fake_id(n, text))
    elif column in spec.name_columns:
        new = state.fake("name", text, lambda n: f"Fake Person {n}")
    else:
        new = _replace_in_text(text, state)
    return Cell(new, cell.quoted)


def _is_header(record: Record, spec: FormatSpec) -> bool:
    known = spec.id_columns | spec.account_columns | spec.name_columns | spec.scale_columns
    names = {normalise_header(c.text) for c in record.cells}
    return len(names & known) >= _MIN_HEADER_MATCHES


def anonymise_text(text: str, fmt: str, scale: Decimal) -> str:
    spec = FORMATS[fmt]
    state = State()
    header: list[str] = []
    out: list[Record] = []
    for record in parse_records(text):
        if _is_header(record, spec):
            header = [normalise_header(c.text) for c in record.cells]
            out.append(record)
            continue
        cells = [
            _anonymise_cell(c, header[i] if i < len(header) else "", spec, scale, state)
            for i, c in enumerate(record.cells)
        ]
        out.append(Record(cells, record.terminator))
    return render_records(out)


def _check_output_path(output: Path) -> None:
    # Resolved parts skip the root and one more level: macOS temp folders sit under /private.
    parts: set[str] = set() if output.is_absolute() else {p.lower() for p in output.parts}
    parts |= {p.lower() for p in Path(os.path.abspath(output)).parts[2:]}
    parts |= {p.lower() for p in output.resolve().parts[2:]}
    if "private" in parts:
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
