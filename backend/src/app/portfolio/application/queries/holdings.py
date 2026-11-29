"""Queries: every Holding with totals, or one Symbol's Holding, at the Latest prices.

The ledger rows come from the read model in one query and are replayed by the pure domain
(no repository on the query side); prices and names come in one batch call each.
"""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date
from uuid import UUID

from app.portfolio.application.errors import HoldingNotFoundError
from app.portfolio.application.ports.outbound.latest_prices import LatestPrices, MarketPrice
from app.portfolio.application.ports.outbound.symbol_catalog import CatalogSymbol, SymbolCatalog
from app.portfolio.application.ports.outbound.transaction_read_model import TransactionReadModel
from app.portfolio.application.queries.views import HoldingRow, HoldingsView, TransactionRow
from app.portfolio.domain.holding import Holding
from app.portfolio.domain.ledger import AccountLedger, holding_of_rows, what_if_holding
from app.portfolio.domain.transaction import EUR, Transaction
from app.portfolio.domain.valuation import HoldingValuation, LatestPrice, ValuedHolding
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId


def _transaction(row: TransactionRow) -> Transaction:
    return Transaction(
        transaction_id=row.id,
        type=row.type,
        trade_date=row.trade_date,
        symbol_id=row.symbol_id,
        quantity=row.quantity,
        price=None if row.price is None else Money(row.price, EUR),
        amount=Money(row.amount, EUR),
        fees=Money(row.fees, EUR),
        source=row.source,
        external_reference=row.external_reference,
    )


def _ledgers(
    rows: Sequence[TransactionRow], *, what_if: bool
) -> tuple[list[Holding], AccountLedger]:
    """Rows in recording order, grouped per Symbol and replayed into Holdings (recording order
    kept). Strict: a sell the rows cannot cover raises `NegativeHoldingError`; a `what_if`
    replay floors such a sell instead."""
    by_symbol: dict[SymbolId, list[Transaction]] = defaultdict(list)
    account: list[Transaction] = []
    for row in rows:
        tx = _transaction(row)
        if tx.symbol_id is None:
            account.append(tx)
        else:
            by_symbol[tx.symbol_id].append(tx)
    replay = what_if_holding if what_if else holding_of_rows
    return [replay(s, txs) for s, txs in by_symbol.items()], AccountLedger(account)


def _row(
    valued: ValuedHolding, summary: CatalogSymbol | None, price: MarketPrice | None
) -> HoldingRow:
    return HoldingRow(
        symbol_id=valued.symbol_id,
        name=None if summary is None else summary.name,
        isin=None if summary is None else summary.isin,
        shares=valued.shares,
        average_cost=valued.average_cost,
        cost_basis=valued.cost_basis,
        current_value=valued.current_value,
        unrealized_gain=valued.unrealized_gain,
        unrealized_gain_pct=valued.unrealized_gain_pct,
        realized_gain=valued.realized_gain,
        dividends=valued.dividends,
        fees_paid=valued.fees_paid,
        price=valued.price,
        price_as_of=valued.price_as_of,
        data_age=None if price is None or valued.price is None else price.data_age,
    )


def _order(row: HoldingRow) -> tuple[bool, str, str]:
    """By name (unknown names last), then Symbol ID for a stable order."""
    return (row.name is None, (row.name or "").casefold(), str(row.symbol_id.value))


class _Valuer:
    def __init__(
        self, reader: TransactionReadModel, prices: LatestPrices, catalog: SymbolCatalog
    ) -> None:
        self._reader = reader
        self._prices = prices
        self._catalog = catalog

    async def _view(self, rows: Sequence[TransactionRow], *, what_if: bool = False) -> HoldingsView:
        holdings, account = _ledgers(rows, what_if=what_if)
        symbol_ids = [holding.symbol_id for holding in holdings]
        prices: Mapping[SymbolId, MarketPrice] = {}
        summaries: Mapping[SymbolId, CatalogSymbol] = {}
        if symbol_ids:
            prices = await self._prices.latest(symbol_ids)
            summaries = await self._catalog.summaries(symbol_ids)
        valued = HoldingValuation.value(
            holdings,
            {s: LatestPrice(p.price, p.as_of) for s, p in prices.items()},
            account.fees_paid(),
        )
        holding_rows = sorted(
            (_row(v, summaries.get(v.symbol_id), prices.get(v.symbol_id)) for v in valued.rows),
            key=_order,
        )
        return HoldingsView(
            rows=holding_rows,
            totals=valued.totals,
            prices_as_of=valued.prices_as_of,
            data_age=next(
                (
                    r.data_age
                    for r in holding_rows
                    if r.data_age is not None and r.price_as_of == valued.prices_as_of
                ),
                None,
            ),
            incomplete=valued.incomplete,
            held_count=sum(1 for r in holding_rows if r.shares > 0),
        )


class GetHoldings(_Valuer):
    async def __call__(self) -> HoldingsView:
        """Every Symbol with Transactions, closed positions included, and the totals (account
        fees in the fees paid). One read-model query, one price call, one catalog call."""
        return await self._view(await self._reader.all_ledger_rows())


class GetHolding(_Valuer):
    async def __call__(
        self, symbol_id: SymbolId, on: date | None = None, leaving_out: UUID | None = None
    ) -> HoldingRow:
        """The Holding after the Transactions up to and including trade date `on` (all when
        `None`), without the Transaction `leaving_out` (the one an edit replaces): the shares an
        order dated `on` is checked against. Raises `HoldingNotFoundError` when no Transaction
        is left. A filtered replay never raises: a sell the remaining rows cannot cover sells
        what is held (shares floor at zero), so an edit's hint stays defined; only `shares` of
        such a row is meaningful. Without a filter the replay is strict."""
        rows = [
            r
            for r in await self._reader.ledger_rows(symbol_id)
            if (on is None or r.trade_date <= on) and r.id != leaving_out
        ]
        if not rows:
            raise HoldingNotFoundError
        view = await self._view(rows, what_if=on is not None or leaving_out is not None)
        if not view.rows:
            raise HoldingNotFoundError
        return view.rows[0]
