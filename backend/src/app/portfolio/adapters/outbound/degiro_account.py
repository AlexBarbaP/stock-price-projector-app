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
in a currency other than EUR that passes every other check is an ignored row: the app handles EUR
only. A row naming a product without an ISIN is a Row error. DEGIRO leaves the header of the
currency column empty; it follows `Change`. Some exports put the currency under `Change` and the
amount in the unnamed column, so either order is read. The fingerprint is
`source|date|ISIN|kind|quantity|amount|n` (Grill Decision 6), with an empty ISIN for an
account-level fee, an empty quantity and the amount rounded as stored.
"""

import re
from collections.abc import Sequence
from decimal import Decimal

from app.portfolio.adapters.outbound.degiro_format import (
    BadValueError,
    Header,
    Layout,
    RowOutcome,
    RowReader,
    check_columns,
    detect_file,
    fingerprint_base,
    parse_date,
    parse_file,
    parse_number,
)
from app.portfolio.application.ports.outbound.broker_statement_parser import ColumnCheck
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
_LAYOUT = Layout(
    names=_NAMES,
    required=("date", "description", "change", "isin", "product", "order_id"),
    claiming=("description", "change", "balance", "product", "isin"),
    wrapped=("product", "description"),
    shown={
        "description": "Description",
        "change": "Change",
        "balance": "Balance",
        "product": "Product",
        "isin": "ISIN",
    },
)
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
_FEE = re.compile(r"\b(?:fees?|costs|stamp duty|zegelrecht|comisión de conectividad)\b|kosten\b")
"""Fee words as whole words, so "Coffee refund" is no fee. Dutch `kosten` closes compounds
(`Aansluitingskosten`, `Valutakosten`), so only its end is a word boundary."""
_DIVIDENDS = ("dividend", "dividenden", "dividendo")
_DEPOSIT = "ingreso"
"""Matched exactly: "Ingreso" alone is a deposit, while "Ingreso Cambio de Divisa" is the credit
side of a currency conversion, so a substring match would mislabel it."""
_TRADE_LINKED = (
    "The row is tied to a trade by its order ID; its fees come from the Transactions file."
)


class DegiroAccountParser:
    @property
    def format(self) -> ImportFormat:
        return ImportFormat.DEGIRO_ACCOUNT

    def market_exchange(self, broker_code: str) -> str | None:
        """The statement names no exchange, so there is no code to map."""
        del broker_code
        return None

    def detect(self, content: str) -> bool:
        return detect_file(content, _LAYOUT)

    def check_columns(self, content: str) -> ColumnCheck:
        return check_columns(content, _LAYOUT)

    def parse(self, content: str) -> ParseResult:
        return parse_file(content, _LAYOUT, self._reader, self._header_problems)

    def _reader(self, header: Header) -> RowReader:
        return _Rows(header, self.format)

    @staticmethod
    def _header_problems(header: Header) -> list[str]:
        problems = header.problems()
        if "change" in header.index and "change" not in header.currency:
            problems.append("The change column has no currency column after it.")
        return problems


class _Rows:
    """Reads the data records of one file. A product takes the currency of its first Parsed
    row in the file, so a later row of that ISIN in another currency is flagged at confirm as
    a non-EUR row, not hidden behind its product's first currency."""

    def __init__(self, header: Header, format: ImportFormat) -> None:
        self._header = header
        self._source = format.source
        self._currencies: dict[str, Currency] = {}

    def __call__(self, line: int, fields: Sequence[str]) -> RowOutcome:
        self._header.check_width(fields)
        if any("\x00" in f for f in fields):
            raise BadValueError("The row holds a NUL character.")
        description = self._cell(fields, "description")
        if self._cell(fields, "order_id"):
            return IgnoredRow(line, _TRADE_LINKED)
        ignored = self._ignore_reason(description.lower())
        if ignored:
            return IgnoredRow(line, ignored)
        is_dividend = description.lower() in _DIVIDENDS
        if not is_dividend and not _FEE.search(description.lower()):
            raise BadValueError(f"The row kind {description!r} is not known.")
        outcome = self._row(line, fields, RowKind.DIVIDEND if is_dividend else RowKind.FEE)
        if not isinstance(outcome, ParsedRow):
            return outcome
        if is_dividend and outcome.amount.currency != EUR:
            code = outcome.amount.currency.code
            return IgnoredRow(line, f"Dividend in {code}; the app handles EUR only")
        if outcome.product is not None:
            self._currencies.setdefault(outcome.product.isin.value, outcome.amount.currency)
        return outcome

    def _cell(self, fields: Sequence[str], key: str) -> str:
        return self._header.cell(fields, key)

    def _row(self, line: int, fields: Sequence[str], kind: RowKind) -> ParsedRow | RowError:
        """The row checked against the Parsed row rules (so a bad row is a Row error, whatever
        its currency)."""
        trade_date = parse_date(self._cell(fields, "date"))
        amount, currency = self._change(fields)
        product = self._product(fields, currency)
        if kind is RowKind.FEE:
            if amount > 0:
                raise BadValueError("The fee is positive (a refund); refunds are not supported.")
            amount = amount.copy_negate()
        isin = "" if product is None else product.isin.value
        return read_row(
            line=line,
            kind=kind,
            trade_date=trade_date,
            product=product,
            quantity=None,
            price=None,
            amount=Money(amount, currency),
            fees=Money.zero(currency),
            fingerprint=fingerprint_base(self._source, trade_date, isin, kind, None, amount),
            source=self._source,
        )

    def _product(self, fields: Sequence[str], currency: Currency) -> ParsedProduct | None:
        name, code = self._cell(fields, "product"), self._cell(fields, "isin")
        if not code:
            if name:
                raise BadValueError(f"The product {name!r} has no ISIN.")
            return None
        isin = ISIN(code)
        return ParsedProduct(name or code, isin, "", self._currencies.get(code, currency))

    @staticmethod
    def _ignore_reason(lowered: str) -> str | None:
        """Why the row is ignored, or None. A fee word wins over the ignore words, so a
        currency conversion fee (`DEGIRO Valutakosten`) is a fee, not a conversion."""
        if lowered == _DEPOSIT:
            return "A deposit is not a transaction."
        if any(word in lowered for word in _WITHHOLDING):
            return "Withholding tax isn't modelled."
        if _FEE.search(lowered):
            return None
        for words, reason in _IGNORED:
            if any(word in lowered for word in words):
                return reason
        return None

    def _change(self, fields: Sequence[str]) -> tuple[Decimal, Currency]:
        named = fields[self._header.index["change"]].strip()
        other = fields[self._header.currency["change"]].strip()
        if _CODE.fullmatch(named):
            code, text = named, other
        else:
            code, text = other, named
        if not code:
            raise BadValueError("The change currency is missing.")
        return parse_number(text, "The change"), Currency(code.upper())
