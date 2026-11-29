"""The DEGIRO Transactions export as a `BrokerStatementParser` (spec 05, ticket 06).

Buys and sells, each with its trade's fees. DEGIRO writes a sell as a negative quantity and fees
as negative numbers; the parser turns both into the positive magnitudes `ParsedRow` wants. The
trade's currency is the price's. The amount is the local value, in its own currency column, which
must be the price's currency (the row is refused otherwise) and carry the money's direction:
negative for a buy, positive for a sell. A positive fee (a refund) is a Row error: `ParsedRow` has
no negative fees. The fingerprint is `source|date|ISIN|kind|quantity|amount|n`, quantity and
amount rounded as stored (ADR 0004), where `n` counts identical rows of the file so far (Grill
Decision 6); the order ID is not part of it.

Header columns are matched by name in English or Dutch; DEGIRO leaves the header of each currency
column empty, and it belongs to the named column before it.
"""

from collections.abc import Sequence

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
    ImportFormat,
    ParsedProduct,
    ParseResult,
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
_LAYOUT = Layout(
    names=_NAMES,
    required=("date", "product", "isin", "exchange", "quantity", "price", "local_value", "fees"),
    claiming=("product", "isin", "quantity", "price", "local_value", "order_id"),
    wrapped=("product",),
    shown={
        "product": "Product",
        "isin": "ISIN",
        "quantity": "Quantity",
        "price": "Price",
        "local_value": "Local value",
        "order_id": "Order ID",
    },
)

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


class DegiroTransactionsParser:
    @property
    def format(self) -> ImportFormat:
        return ImportFormat.DEGIRO_TRANSACTIONS

    def market_exchange(self, broker_code: str) -> str | None:
        return _EXCHANGES.get(broker_code.strip().upper())

    def detect(self, content: str) -> bool:
        return detect_file(content, _LAYOUT)

    def check_columns(self, content: str) -> ColumnCheck:
        return check_columns(content, _LAYOUT)

    def parse(self, content: str) -> ParseResult:
        return parse_file(content, _LAYOUT, self._reader)

    def _reader(self, header: Header) -> RowReader:
        def read(line: int, fields: Sequence[str]) -> RowOutcome:
            return self._read(header, line, fields)

        return read

    def _read(self, header: Header, line: int, fields: Sequence[str]) -> RowOutcome:
        header.check_width(fields)

        def required(key: str, what: str) -> str:
            text = header.cell(fields, key)
            if not text:
                raise BadValueError(f"{what} is missing.")
            return text

        def currency_of(key: str, default: Currency | None) -> Currency:
            code = fields[header.currency[key]].strip() if key in header.currency else ""
            if code:
                return Currency(code)
            if default is None:
                raise BadValueError(f"The {key.replace('_', ' ')} currency is missing.")
            return default

        trade_date = parse_date(required("date", "The date"))
        name = required("product", "The product name")
        isin = ISIN(required("isin", "The ISIN"))
        exchange = required("exchange", "The reference exchange")
        quantity = parse_number(required("quantity", "The quantity"), "The quantity")
        price = parse_number(required("price", "The price"), "The price")
        local = parse_number(required("local_value", "The local value"), "The local value")
        trade_currency = currency_of("price", None)
        local_currency = currency_of("local_value", None)
        if quantity and not (local < 0 < quantity or quantity < 0 < local):
            raise BadValueError(
                "The local value's sign does not match the quantity: a buy pays (negative), "
                "a sell receives (positive)."
            )
        fee = self._fee(header.cell(fields, "fees"), currency_of("fees", EUR))
        autofx = self._fee(header.cell(fields, "autofx"), EUR, "The AutoFX fee")
        if autofx.amount:
            if autofx.currency != fee.currency:
                raise BadValueError("The AutoFX fee (EUR) and the fee are in different currencies.")
            fee = Money(fee.amount + autofx.amount, fee.currency)

        product = ParsedProduct(name, isin, exchange, trade_currency)
        kind = RowKind.SELL if quantity < 0 else RowKind.BUY
        amount = local.copy_abs()
        size = quantity.copy_abs()
        return read_row(
            line=line,
            kind=kind,
            trade_date=trade_date,
            product=product,
            quantity=size,
            price=Money(price, trade_currency),
            amount=Money(amount, local_currency),
            fees=fee,
            fingerprint=fingerprint_base(
                self.format.source, trade_date, isin.value, kind, size, amount
            ),
            source=self.format.source,
        )

    @staticmethod
    def _fee(text: str, currency: Currency, what: str = "The fee") -> Money:
        if not text:
            return Money.zero(currency)
        value = parse_number(text, what)
        if value > 0:
            raise BadValueError(f"{what} is positive (a refund); refunds are not supported.")
        return Money(value.copy_negate(), currency)
