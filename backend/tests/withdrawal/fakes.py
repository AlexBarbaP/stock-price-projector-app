"""Fake `PortfolioApi` and `ValuationApi` for the withdrawal HTTP seam (spec 10, seam 2).

Each counts its calls so a test can check that a recalculation reads each module once.
"""

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from httpx import Response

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
from tests.support.n_plus_one import query_budget

EUR = Currency("EUR")
_ZERO = Decimal(0)


def holding(symbol_id: SymbolId, shares: str, value: str | None) -> HoldingRow:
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
        price_as_of=None,
        data_age=None,
    )


def cash_flow(day: date, kind: TransactionType, net: str, symbol_id: SymbolId) -> CashFlow:
    return CashFlow(
        transaction_id=uuid4(),
        trade_date=day,
        type=kind,
        symbol_id=symbol_id,
        quantity=None,
        gross_amount=abs(Decimal(net)),
        fees=_ZERO,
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
        return HoldingsView(self.rows, totals, None, None, False)

    async def cash_flows(self, period: DateRange | None) -> Sequence[CashFlow]:
        self.cash_flow_periods.append(period)
        return [f for f in self.flows if period is None or period.contains(f.trade_date)]

    async def record_sell(self, command: RecordSell) -> TransactionRecordedResult:
        """Records the sell as a cash flow (net = quantity x price - fees), like the real one."""
        if self.sell_error is not None:
            raise self.sell_error
        self.sells.append(command)
        net = command.quantity * command.price - command.fees
        flow = cash_flow(command.trade_date, TransactionType.SELL, str(net), command.symbol_id)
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
