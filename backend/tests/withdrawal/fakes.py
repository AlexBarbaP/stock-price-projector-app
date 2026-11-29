"""Fake `PortfolioApi`, `ValuationApi` and `MarketdataApi` for the withdrawal seams (spec 10,
seam 2; spec 11, seams 2 and 3).

Each counts its calls so a test can check that a recalculation reads each module once. The fake
valuation runs the real `simulate_gbm`: the longevity seams use the one published GBM.
"""

import asyncio
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from httpx import Response

from app.marketdata.application.api import (
    LatestPrice,
    ListingSummary,
    PriceHistoryStamp,
    PricePoint,
    PriceSeries,
    SymbolSummary,
)
from app.platform.events.dispatcher import Dispatcher
from app.portfolio.application.api import (
    CashFlow,
    HoldingRow,
    HoldingsTotals,
    HoldingsView,
    RecordSell,
    TransactionRecordedResult,
    TransactionType,
)
from app.shared_kernel.currency import Currency
from app.shared_kernel.date_range import DateRange
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.api import (
    GbmSimulationRequest,
    GbmSimulationResult,
    LabelThresholds,
    PeriodPreset,
    SellWindow,
    SymbolLabelView,
    WindowValuation,
    WindowValuations,
)
from app.valuation.application.simulate_gbm import simulate_gbm
from tests.support.n_plus_one import query_budget

EUR = Currency("EUR")
_ZERO = Decimal(0)


def holding(
    symbol_id: SymbolId, shares: str, value: str | None, price_as_of: datetime | None = None
) -> HoldingRow:
    return HoldingRow(
        symbol_id=symbol_id,
        name="Fake ETF",
        isin=None,
        shares=Decimal(shares),
        average_cost=_ZERO,
        cost_basis=_ZERO,
        current_value=None if value is None else Decimal(value),
        unrealized_gain=None,
        unrealized_gain_pct=None,
        realized_gain=_ZERO,
        dividends=_ZERO,
        fees_paid=_ZERO,
        price=None,
        price_as_of=price_as_of,
        data_age=None,
    )


def cash_flow(
    day: date,
    kind: TransactionType,
    net: str,
    symbol_id: SymbolId,
    *,
    quantity: str | None = None,
    price: str | None = None,
    fees: str = "0",
) -> CashFlow:
    return CashFlow(
        transaction_id=uuid4(),
        trade_date=day,
        type=kind,
        symbol_id=symbol_id,
        quantity=None if quantity is None else Decimal(quantity),
        price=None if price is None else Decimal(price),
        gross_amount=abs(Decimal(net)) + Decimal(fees),
        fees=Decimal(fees),
        net_amount=Decimal(net),
    )


@dataclass
class FakePortfolio:
    rows: list[HoldingRow] = field(default_factory=list[HoldingRow])
    flows: list[CashFlow] = field(default_factory=list[CashFlow])
    holdings_calls: int = 0
    unavailable: bool = False
    cash_flow_periods: list[DateRange | None] = field(default_factory=list[DateRange | None])
    sells: list[RecordSell] = field(default_factory=list[RecordSell])
    sell_error: Exception | None = None
    """Raised by `record_sell` instead of recording."""

    async def holdings(self) -> HoldingsView:
        self.holdings_calls += 1
        if self.unavailable:
            raise RuntimeError("portfolio unavailable (test)")
        totals = HoldingsTotals(_ZERO, _ZERO, _ZERO, None, _ZERO, _ZERO, _ZERO)
        return HoldingsView(self.rows, totals, None, None, False, len(self.rows))

    async def cash_flows(self, period: DateRange | None) -> Sequence[CashFlow]:
        self.cash_flow_periods.append(period)
        return [f for f in self.flows if period is None or period.contains(f.trade_date)]

    async def record_sell(self, command: RecordSell) -> TransactionRecordedResult:
        """Records the sell as a cash flow (net = quantity x price - fees), like the real one."""
        if self.sell_error is not None:
            raise self.sell_error
        self.sells.append(command)
        net = command.quantity * command.price - command.fees
        flow = cash_flow(
            command.trade_date,
            TransactionType.SELL,
            str(net),
            command.symbol_id,
            quantity=str(command.quantity),
            price=str(command.price),
            fees=str(command.fees),
        )
        self.flows.append(flow)
        return TransactionRecordedResult(flow.transaction_id)

    async def symbol_in_use(self, symbol_id: SymbolId) -> bool:
        raise NotImplementedError


def valuation(
    symbol_id: SymbolId,
    score: int | None,
    high_target: str | None,
    *,
    currency: Currency = EUR,
    thresholds: LabelThresholds | None = None,
) -> WindowValuation:
    label = None if score is None else (thresholds or LabelThresholds()).classify(score)
    target = None if high_target is None else Money(Decimal(high_target), currency)
    return WindowValuation(
        symbol_id=symbol_id,
        period=PeriodPreset.ONE_YEAR,
        last_price_date=date(2026, 1, 1),
        window_end=date(2026, 2, 1),
        score=score,
        label=label,
        high_target=target,
        low_target=None,
        fair_target=None,
        notices=(),
    )


@dataclass
class FakeValuation:
    items: dict[SymbolId, WindowValuation] = field(default_factory=dict[SymbolId, WindowValuation])
    thresholds: LabelThresholds = field(default_factory=LabelThresholds)
    unavailable: bool = False
    delay: float = 0.0
    simulations: int = 0
    """Seconds each call takes, to widen a race window in a concurrency test."""
    calls: list[tuple[tuple[SymbolId, ...], SellWindow]] = field(
        default_factory=list[tuple[tuple[SymbolId, ...], SellWindow]]
    )

    async def window_valuations(
        self, symbol_ids: Sequence[SymbolId], window: SellWindow
    ) -> WindowValuations:
        self.calls.append((tuple(symbol_ids), window))
        if self.unavailable:
            raise RuntimeError("valuation unavailable (test)")
        if self.delay:
            await asyncio.sleep(self.delay)
        wanted = set(symbol_ids)
        return WindowValuations(
            {s: v for s, v in self.items.items() if s in wanted}, self.thresholds
        )

    async def current_labels(self) -> Sequence[SymbolLabelView]:
        raise NotImplementedError

    async def simulate_gbm(self, request: GbmSimulationRequest) -> GbmSimulationResult:
        self.simulations += 1
        return simulate_gbm(request)


@dataclass
class FakeMarketdata:
    """Stored adjusted closes per Symbol (EUR); only the batch series read is served."""

    closes: dict[SymbolId, dict[date, Decimal]] = field(
        default_factory=dict[SymbolId, dict[date, Decimal]]
    )
    batch_calls: list[tuple[tuple[SymbolId, ...], DateRange]] = field(
        default_factory=list[tuple[tuple[SymbolId, ...], DateRange]]
    )

    stamp_calls: int = 0

    def flat(self, symbol_id: SymbolId, close: str, days: int = 10) -> None:
        """`days` weekdays from 2026-01-05 at the same close."""
        start = date(2026, 1, 5)
        weekdays = [start + timedelta(days=i) for i in range(days * 2)]
        chosen = [d for d in weekdays if d.weekday() < 5][:days]
        self.closes[symbol_id] = dict.fromkeys(chosen, Decimal(close))

    async def adjusted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        self.batch_calls.append((tuple(symbol_ids), period))
        return {
            s: PriceSeries(
                s,
                EUR,
                [
                    PricePoint(day, close)
                    for day, close in sorted(self.closes.get(s, {}).items())
                    if period.contains(day)
                ],
            )
            for s in symbol_ids
        }

    async def price_history_stamps(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, PriceHistoryStamp]:
        self.stamp_calls += 1
        return {
            s: PriceHistoryStamp(s, min(days), max(days), len(days))
            for s in symbol_ids
            if (days := self.closes.get(s))
        }

    async def symbol_summaries(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSummary]:
        raise NotImplementedError

    async def find_symbols_by_isins(
        self, isins: Sequence[ISIN]
    ) -> Mapping[ISIN, Sequence[SymbolSummary]]:
        raise NotImplementedError

    async def added_symbol_ids(self) -> Sequence[SymbolId]:
        raise NotImplementedError

    async def adjusted_close_series(self, symbol_id: SymbolId, period: DateRange) -> PriceSeries:
        raise NotImplementedError

    async def quoted_close_series(self, symbol_id: SymbolId, period: DateRange) -> PriceSeries:
        raise NotImplementedError

    async def quoted_close_series_batch(
        self, symbol_ids: Sequence[SymbolId], period: DateRange
    ) -> Mapping[SymbolId, PriceSeries]:
        raise NotImplementedError

    async def latest_prices(self, symbol_ids: Sequence[SymbolId]) -> Mapping[SymbolId, LatestPrice]:
        raise NotImplementedError

    async def listings_of_isin(self, isin: ISIN) -> Sequence[ListingSummary]:
        raise NotImplementedError


def symbol(n: int) -> SymbolId:
    return SymbolId(UUID(int=n))


A = symbol(0xA)
B = symbol(0xB)
C = symbol(0xC)
OCTOBER_15 = datetime(2026, 10, 15, 10, 0, tzinfo=UTC)

type Put = Callable[..., Awaitable[Response]]


async def drain(dispatcher: Dispatcher) -> None:
    while True:
        with query_budget():
            if not (await dispatcher.run_once()).work_done:
                return
