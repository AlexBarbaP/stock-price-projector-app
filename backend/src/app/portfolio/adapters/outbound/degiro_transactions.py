"""The DEGIRO Transactions export as a `BrokerStatementParser` (spec 05, ticket 06).

Buys and sells, each with its trade's fees. DEGIRO writes a sell as a negative quantity and fees
as negative numbers; the parser turns both into the positive magnitudes `ParsedRow` wants. The
trade's currency is the price's. A positive fee (a refund) is a Row error: `ParsedRow` has no
negative fees. The fingerprint is `source|date|ISIN|kind|quantity|amount|n` where `n` counts
identical rows of the file so far (Grill Decision 6); the order ID is not part of it.

Header columns are matched by name in English or Dutch; DEGIRO leaves the header of each currency
column empty, and it belongs to the named column before it.
"""

import csv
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
    strip_line_prefix,
)
from app.portfolio.domain.imports import (
    ImportFormat,
    ParsedProduct,
    ParsedRow,
    ParseResult,
    RowError,
    RowKind,
    read_row,
)
from app.shared_kernel.currency import Currency
from app.shared_kernel.errors import InvalidValueError
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money

_NAMES = {
    **dict.fromkeys(("date", "datum"), "date"),
    **dict.fromkeys(("time", "tijd"), "time"),
    "product": "product",
    "isin": "isin",
    **dict.fromkeys(("reference exchange", "referentiebeurs", "beurs"), "exchange"),
    **dict.fromkeys(("venue", "uitvoeringsplaats", "plaats van uitvoering"), "venue"),
    **dict.fromkeys(("quantity", "aantal"), "quantity"),
    **dict.fromkeys(("price", "koers"), "price"),
    **dict.fromkeys(("local value", "lokale waarde"), "local_value"),
    **dict.fromkeys(("value eur", "waarde eur", "value", "waarde"), "value"),
    **dict.fromkeys(("exchange rate", "wisselkoers"), "exchange_rate"),
    **dict.fromkeys(
        (
            "transaction and/or third party fees eur",
            "transaction and/or third party fees",
            "transactiekosten en/of kosten van derden eur",
            "transactiekosten en/of kosten van derden",
        ),
        "fees",
    ),
    **dict.fromkeys(("autofx fee", "autofx-kosten", "autofx costs"), "autofx"),
    **dict.fromkeys(("total eur", "totaal eur", "total", "totaal"), "total"),
    **dict.fromkeys(("order id", "order-id"), "order_id"),
}
_REQUIRED = ("date", "product", "isin", "exchange", "quantity", "price", "local_value", "fees")
_CLAIMING = ("product", "isin", "quantity", "price", "local_value", "order_id")

_EXCHANGES = {
    "XAM": "XAMS",
    "EAM": "XAMS",
    "EPA": "XPAR",
    "MIL": "XMIL",
    "XET": "XETR",
    "FRA": "XFRA",
    "LSE": "XLON",
    "EBS": "XSWX",
    "BRU": "XBRU",
    "MAD": "XMAD",
    "VIE": "XWBO",
    "OSL": "XOSL",
    "STO": "XSTO",
    "CPH": "XCSE",
    "HEL": "XHEL",
    "ISE": "XDUB",
    "LIS": "XLIS",
    "STU": "XSTU",
}
"""DEGIRO reference exchange codes to Market Data's exchange identifiers (ISO 10383 MICs)."""

_EUR = Currency("EUR")


class _Header:
    def __init__(self, fields: list[str]) -> None:
        self.index, self.currency, self.unknown = header_columns(fields, _NAMES)


class DegiroTransactionsParser:
    @property
    def format(self) -> ImportFormat:
        return ImportFormat.DEGIRO_TRANSACTIONS

    def market_exchange(self, broker_code: str) -> str | None:
        return _EXCHANGES.get(broker_code.strip().upper())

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
        errors: list[RowError] = []
        seen: dict[str, int] = {}
        width = len(header.unknown) + len(header.index) + len(header.currency)
        text = tuple(header.index[k] for k in ("product",) if k in header.index)
        for line, fields in join_continuations(records, text, width)[1:]:
            try:
                outcome = self._read(header, line, fields, seen)
            except (BadValueError, InvalidValueError) as e:
                outcome = RowError(line, strip_line_prefix(str(e)))
            if isinstance(outcome, RowError):
                errors.append(RowError(outcome.line, strip_line_prefix(outcome.reason)))
            else:
                rows.append(outcome)
        return ParseResult(tuple(rows), (), tuple(errors))

    @staticmethod
    def _header_problems(header: _Header) -> list[str]:
        problems = [f"Unknown column {name!r}." for name in header.unknown]
        problems.extend(
            f"The {key.replace('_', ' ')} column is missing."
            for key in _REQUIRED
            if key not in header.index
        )
        return problems

    def _read(
        self, header: _Header, line: int, fields: Sequence[str], seen: dict[str, int]
    ) -> ParsedRow | RowError:
        if len(fields) != len(header.unknown) + len(header.index) + len(header.currency):
            raise BadValueError(f"The row has {len(fields)} fields, the header has more or fewer.")

        def cell(key: str) -> str:
            return fields[header.index[key]].strip() if key in header.index else ""

        def required(key: str, what: str) -> str:
            if not cell(key):
                raise BadValueError(f"{what} is missing.")
            return cell(key)

        def currency_of(key: str, default: Currency | None) -> Currency:
            code = fields[header.currency[key]].strip() if key in header.currency else ""
            if code:
                return Currency(code)
            if default is None:
                raise BadValueError(f"The {key.replace('_', ' ')} currency is missing.")
            return default

        trade_date = parse_date(required("date", "The date"))
        name = required("product", "The product name")
        isin = ISIN(required("isin", "The ISIN")).value
        exchange = required("exchange", "The reference exchange")
        quantity = parse_number(required("quantity", "The quantity"), "The quantity")
        price = parse_number(required("price", "The price"), "The price")
        local = parse_number(required("local_value", "The local value"), "The local value")
        trade_currency = currency_of("price", None)
        fee = self._fee(cell("fees"), currency_of("fees", _EUR))
        autofx = self._fee(cell("autofx"), _EUR, "The AutoFX fee")
        if autofx.amount:
            if autofx.currency != fee.currency:
                raise BadValueError("The AutoFX fee (EUR) and the fee are in different currencies.")
            fee = Money(fee.amount + autofx.amount, fee.currency)

        product = ParsedProduct(name, isin, exchange, trade_currency)
        kind = RowKind.SELL if quantity < 0 else RowKind.BUY
        amount = abs(local)
        fingerprint = self._fingerprint(seen, trade_date, isin, kind, abs(quantity), amount)
        return read_row(
            line=line,
            kind=kind,
            trade_date=trade_date,
            product=product,
            quantity=abs(quantity),
            price=Money(price, trade_currency),
            amount=Money(amount, trade_currency),
            fees=fee,
            fingerprint=fingerprint,
            source=self.format.source,
        )

    @staticmethod
    def _fee(text: str, currency: Currency, what: str = "The fee") -> Money:
        if not text:
            return Money.zero(currency)
        value = parse_number(text, what)
        if value > 0:
            raise BadValueError(f"{what} is positive (a refund); refunds are not supported.")
        return Money(-value, currency)

    def _fingerprint(
        self,
        seen: dict[str, int],
        trade_date: date,
        isin: str,
        kind: RowKind,
        quantity: Decimal,
        amount: Decimal,
    ) -> str:
        base = (
            f"{self.format.source.value}|{trade_date.isoformat()}|{isin}|{kind.value}"
            f"|{_plain(quantity)}|{_plain(amount)}"
        )
        seen[base] = seen.get(base, 0) + 1
        return f"{base}|{seen[base]}"


def _plain(value: Decimal) -> str:
    """The number without trailing zeros or an exponent: 1035.40 and 1035.4 read the same."""
    return format(value.normalize(), "f")
