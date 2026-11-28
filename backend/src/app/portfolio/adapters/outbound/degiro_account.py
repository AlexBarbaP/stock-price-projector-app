"""The DEGIRO Account statement as a `BrokerStatementParser` (spec 05, ticket 07).

Reads fees not tied to a trade (account-level, or with a product) and dividends at the gross
amount. Everything else DEGIRO books is an ignored row with a reason: deposits, withdrawals, cash
sweeps, FX conversions, interest, withholding tax, and any row carrying an order ID (the trade and
its fees come from the Transactions file, so a fee is never counted twice; Grill Decisions 4, 5).
A description the parser does not know is a Row error (S7).

The statement has no exchange column, so a product comes with an empty exchange code and
`market_exchange` knows no code: the owner matches each product once and the mapping is remembered
under the empty code. Headers are English or Dutch; descriptions are English, Dutch or the
Spanish ones of the owner's sample (each mapped to the kind of its English equivalent). A dividend
in a currency other than EUR is an ignored row: the app handles EUR only. DEGIRO leaves the header
of the currency column empty; it follows `Change`. Some exports put the currency under `Change`
and the amount in the unnamed column, so either order is read. The fingerprint is
`source|date|ISIN|kind|quantity|amount|n` (Grill Decision 6), with an empty ISIN for an
account-level fee and an empty quantity.
"""

import csv
import re
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from app.portfolio.adapters.outbound.degiro_format import (
    BadValueError,
    header_columns,
    join_continuations,
    parse_date,
    parse_number,
    read_records,
)
from app.portfolio.domain.imports import (
    IgnoredRow,
    ImportFormat,
    ParsedProduct,
    ParsedRow,
    ParseResult,
    RowError,
    RowKind,
    read_row,
)
from app.portfolio.domain.transaction import EUR
from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money

_NAMES = {
    **dict.fromkeys(("date", "datum"), "date"),
    **dict.fromkeys(("time", "tijd"), "time"),
    **dict.fromkeys(("value date", "valutadatum"), "value_date"),
    "product": "product",
    "isin": "isin",
    **dict.fromkeys(("description", "omschrijving"), "description"),
    "fx": "fx",
    **dict.fromkeys(("change", "mutatie"), "change"),
    **dict.fromkeys(("balance", "saldo"), "balance"),
    **dict.fromkeys(("order id", "order-id"), "order_id"),
}
_REQUIRED = ("date", "description", "change", "isin", "product", "order_id")
_CLAIMING = ("description", "change", "balance", "product", "isin")
_CODE = re.compile(r"[A-Za-z]{3}")

_WITHHOLDING = ("dividend tax", "dividendbelasting", "retención del dividendo")
_IGNORED = (
    (("deposit", "storting"), "A deposit is not a transaction."),
    (("cambio de divisa",), "A currency conversion is not a transaction."),
    (("withdrawal", "opname"), "A withdrawal is not a transaction."),
    (("cash sweep", "overboeking", "cuenta de efectivo"), "A cash sweep is not a transaction."),
    (
        ("currency debit", "currency credit", "valuta"),
        "A currency conversion is not a transaction.",
    ),
    (("interest", "rente"), "Interest is not a transaction."),
)
_FEES = ("fee", "kosten", "costs", "stamp duty", "zegelrecht", "comisión de conectividad")
_TRADE_LINKED = (
    "The row is tied to a trade by its order ID; its fees come from the Transactions file."
)


class _Header:
    def __init__(self, fields: list[str]) -> None:
        self.index, self.currency, self.unknown = header_columns(fields, _NAMES)


class DegiroAccountParser:
    @property
    def format(self) -> ImportFormat:
        return ImportFormat.DEGIRO_ACCOUNT

    def market_exchange(self, broker_code: str) -> str | None:
        """The statement names no exchange, so there is no code to map."""
        del broker_code
        return None

    def detect(self, content: str) -> bool:
        try:
            records = read_records(content)
        except csv.Error, ValueError:
            return False
        if not records:
            return False
        return all(key in _Header(records[0][1]).index for key in _CLAIMING)

    def parse(self, content: str) -> ParseResult:
        try:
            records = read_records(content)
        except (csv.Error, ValueError) as e:
            return ParseResult((), (), (RowError(1, f"The file is not readable CSV: {e}"),))
        if not records:
            return ParseResult((), (), (RowError(1, "The file is empty."),))
        header = _Header(records[0][1])
        problems = self._header_problems(header)
        if problems:
            return ParseResult((), (), tuple(RowError(1, p) for p in problems))
        rows: list[ParsedRow] = []
        ignored: list[IgnoredRow] = []
        errors: list[RowError] = []
        seen: dict[str, int] = {}
        text = tuple(header.index[k] for k in ("product", "description") if k in header.index)
        for line, fields in join_continuations(records, text)[1:]:
            try:
                outcome = self._read(header, line, fields, seen)
            except (BadValueError, InvalidValueError) as e:
                outcome = RowError(line, str(e))
            if isinstance(outcome, RowError):
                errors.append(RowError(outcome.line, outcome.reason))
            elif isinstance(outcome, IgnoredRow):
                ignored.append(outcome)
            else:
                rows.append(outcome)
        return ParseResult(tuple(rows), tuple(ignored), tuple(errors))

    @staticmethod
    def _header_problems(header: _Header) -> list[str]:
        problems = [f"Unknown column {name!r}." for name in header.unknown]
        problems.extend(
            f"The {key.replace('_', ' ')} column is missing."
            for key in _REQUIRED
            if key not in header.index
        )
        if "change" in header.index and "change" not in header.currency:
            problems.append("The change column has no currency column after it.")
        return problems

    def _read(
        self, header: _Header, line: int, fields: Sequence[str], seen: dict[str, int]
    ) -> ParsedRow | IgnoredRow | RowError:
        if len(fields) != len(header.unknown) + len(header.index) + len(header.currency):
            raise BadValueError(f"The row has {len(fields)} fields, the header has more or fewer.")
        if any("\x00" in f for f in fields):
            raise BadValueError("The row holds a NUL character.")

        def cell(key: str) -> str:
            return fields[header.index[key]].strip() if key in header.index else ""

        description = cell("description")
        lowered = description.lower()
        if cell("order_id"):
            return IgnoredRow(line, _TRADE_LINKED)
        ignored = self._ignore_reason(lowered)
        if ignored:
            return IgnoredRow(line, ignored)
        is_dividend = lowered in ("dividend", "dividenden", "dividendo")
        if not is_dividend and not any(word in lowered for word in _FEES):
            raise BadValueError(f"The row kind {description!r} is not known.")

        trade_date = parse_date(cell("date"))
        amount, currency = self._change(fields, header)
        if is_dividend and currency != EUR:
            return IgnoredRow(line, f"Dividend in {currency.code}; the app handles EUR only")
        isin = ISIN(cell("isin")) if cell("isin") else None
        product = (
            None
            if isin is None
            else ParsedProduct(cell("product") or isin.value, isin, "", currency)
        )
        kind = RowKind.DIVIDEND if is_dividend else RowKind.FEE
        if kind is RowKind.FEE:
            if amount > 0:
                raise BadValueError("The fee is positive (a refund); refunds are not supported.")
            amount = -amount
        fingerprint = self._fingerprint(
            seen, trade_date, "" if isin is None else isin.value, kind, amount
        )
        return read_row(
            line=line,
            kind=kind,
            trade_date=trade_date,
            product=product,
            quantity=None,
            price=None,
            amount=Money(amount, currency),
            fees=Money.zero(currency),
            fingerprint=fingerprint,
            source=self.format.source,
        )

    @staticmethod
    def _ignore_reason(lowered: str) -> str | None:
        if lowered == "ingreso":
            return "A deposit is not a transaction."
        if any(word in lowered for word in _WITHHOLDING):
            return "Withholding tax isn't modelled."
        if any(word in lowered for word in _FEES):
            return None
        for words, reason in _IGNORED:
            if any(word in lowered for word in words):
                return reason
        return None

    @staticmethod
    def _change(fields: Sequence[str], header: _Header) -> tuple[Decimal, Currency]:
        named = fields[header.index["change"]].strip()
        other = fields[header.currency["change"]].strip()
        if _CODE.fullmatch(named):
            code, text = named, other
        else:
            code, text = other, named
        if not code:
            raise BadValueError("The change currency is missing.")
        return parse_number(text, "The change"), Currency(code.upper())

    def _fingerprint(
        self, seen: dict[str, int], trade_date: date, isin: str, kind: RowKind, amount: Decimal
    ) -> str:
        base = (
            f"{self.format.source.value}|{trade_date.isoformat()}|{isin}|{kind.value}"
            f"||{format(amount.normalize(), 'f')}"
        )
        seen[base] = seen.get(base, 0) + 1
        return f"{base}|{seen[base]}"
