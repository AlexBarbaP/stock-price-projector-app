"""GetWindowValuations with a fake batch price source and fake settings (application seam)."""

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID

from app.platform.compute import InlineComputeExecutor
from app.shared_kernel.currency import Currency
from app.shared_kernel.money import Money
from app.shared_kernel.symbol_id import SymbolId
from app.valuation.application.ports.outbound.price_series_source import SymbolSeries
from app.valuation.application.window_valuations import GetWindowValuations
from app.valuation.domain.analysis_period import PeriodPreset
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.sell_window import SellWindow
from app.valuation.domain.target_source import DefaultModel
from app.valuation.domain.valuation import LabelThresholds, ValuationLabel
from app.valuation.domain.valuation_settings import ValuationSettings
from tests.valuation.series_support import held

EUR = Currency("EUR")
START = date(2024, 1, 1)


def wobbly(slope: float, days: int = 500) -> PriceSeries:
    dates = [START + timedelta(days=i) for i in range(days)]
    closes = [100 + slope * i + 3 * math.sin(i / 7) for i in range(days)]
    return PriceSeries.of(dates, closes)


def symbols(n: int) -> list[SymbolId]:
    return [SymbolId(UUID(int=i + 1)) for i in range(n)]


class FakeBatchSource:
    def __init__(self, held: Mapping[SymbolId, SymbolSeries]) -> None:
        self.held = held
        self.calls: list[list[SymbolId]] = []

    async def full_series_batch(
        self, symbol_ids: Sequence[SymbolId]
    ) -> Mapping[SymbolId, SymbolSeries]:
        self.calls.append(list(symbol_ids))
        return {s: self.held[s] for s in symbol_ids if s in self.held}


class FakeSettings:
    def __init__(self, settings: ValuationSettings) -> None:
        self.settings = settings

    async def get(self) -> ValuationSettings:
        return self.settings


def build(n: int = 5, settings: ValuationSettings | None = None):
    ids = symbols(n)
    source = FakeBatchSource({s: held(wobbly(0.1 + i / 50), EUR) for i, s in enumerate(ids)})
    fake_settings = FakeSettings(settings or ValuationSettings())
    return (
        ids,
        source,
        fake_settings,
        GetWindowValuations(source, fake_settings, InlineComputeExecutor()),
    )


async def test_five_symbols_one_price_call_period_1y_and_money_targets() -> None:
    ids, source, _, query = build()

    result = await query(ids, SellWindow.months(1))

    assert len(source.calls) == 1
    assert set(result.items) == set(ids)
    for item in result.items.values():
        assert item.period is PeriodPreset.ONE_YEAR
        assert item.last_price_date == START + timedelta(days=499)
        assert item.window_end == date(2025, 6, 14)
        assert isinstance(item.high_target, Money)
        assert item.high_target.currency == EUR
        assert item.high_target.amount == item.high_target.amount.quantize(Decimal("0.0001"))
        assert item.low_target is not None and item.fair_target is not None
        assert item.low_target.amount <= item.fair_target.amount <= item.high_target.amount
        assert item.score is not None and item.label is not None


async def test_a_symbol_without_prices_is_absent() -> None:
    ids, _, _, query = build(2)

    result = await query([*ids, SymbolId(UUID(int=99))], SellWindow.months(1))

    assert set(result.items) == set(ids)


async def test_a_default_model_without_a_score_falls_back_with_a_notice() -> None:
    settings = replace(ValuationSettings(), target_source=DefaultModel(ModelId.MONTE_CARLO))
    ids, _, _, query = build(1, settings)

    item = (await query(ids, SellWindow.months(1))).items[ids[0]]

    assert [n.kind for n in item.notices] == ["score_from_consensus"]
    assert item.score is not None and item.high_target is not None


async def test_the_thresholds_are_the_stored_ones_and_follow_a_change() -> None:
    ids, _, fake_settings, query = build(1)

    first = await query(ids, SellWindow.months(1))
    fake_settings.settings = replace(
        fake_settings.settings, thresholds=LabelThresholds(lower=-10, upper=20)
    )
    second = await query(ids, SellWindow.months(1))

    assert first.thresholds.classify(34) is ValuationLabel.OVERPRICED
    assert second.thresholds.classify(15) is ValuationLabel.ON_PRICE
    assert second.thresholds.classify(21) is ValuationLabel.OVERPRICED
