"""Stored settings drive ProjectSymbol; UpdateValuationSettings saves and publishes."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

import pytest

from app.platform.clock import FixedClock
from app.platform.compute import InlineComputeExecutor
from app.ports.events import DomainEvent
from app.shared_kernel.errors import InvalidValueError
from app.valuation.application.api import ValuationSettingsChanged
from app.valuation.application.errors import StaleSettingsError
from app.valuation.application.project_symbol import ProjectSymbol
from app.valuation.application.update_valuation_settings import UpdateValuationSettings
from app.valuation.domain.consensus import ModelWeights
from app.valuation.domain.model_result import ModelId
from app.valuation.domain.models.trend_channel import TrendChannelParams
from app.valuation.domain.price_series import PriceSeries
from app.valuation.domain.valuation import LabelThresholds
from app.valuation.domain.valuation_settings import ModelParameters, ValuationSettings
from tests.valuation.test_project_symbol import (
    CLOCK,
    MAX,
    ONE_WEEK,
    RESIDUAL_CLOSES,
    START,
    SYMBOL,
    FakeCache,
    FakeSettings,
    FakeSource,
)


def _project(settings: ValuationSettings) -> tuple[ProjectSymbol, FakeSource]:
    days = [START + timedelta(days=i) for i in range(len(RESIDUAL_CLOSES))]
    source = FakeSource(PriceSeries.of(days, RESIDUAL_CLOSES))
    return ProjectSymbol(source, FakeSettings(settings), FakeCache(), CLOCK, INLINE), source


async def test_projection_uses_the_stored_k() -> None:
    settings = ValuationSettings(
        parameters=ModelParameters(trend_channel=TrendChannelParams(k=2.0))
    )
    use_case, _ = _project(settings)

    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    trend = projection.models[0]
    assert trend.targets is not None
    assert trend.targets.low == Decimal("81.8731")
    assert trend.targets.high == Decimal("122.1403")


async def test_projection_uses_the_stored_weights() -> None:
    baseline, _ = _project(ValuationSettings())
    settings = ValuationSettings(
        weights=ModelWeights(
            {
                ModelId.TREND_CHANNEL: 0,
                ModelId.MONTE_CARLO: Decimal("33.34"),
                ModelId.RECORD_HIGH: Decimal("33.33"),
                ModelId.TECHNICAL: Decimal("33.33"),
            }
        )
    )
    use_case, _ = _project(settings)

    default = await baseline.execute(SYMBOL, MAX, ONE_WEEK)
    projection = await use_case.execute(SYMBOL, MAX, ONE_WEEK)

    assert ModelId.TREND_CHANNEL in default.consensus.models_used
    assert projection.consensus.models_used == (ModelId.MONTE_CARLO, ModelId.RECORD_HIGH)
    # Trend channel scores 50 and record high 100: without the trend channel only 100 remains.
    assert (default.consensus.score, projection.consensus.score) == (75, 100)
    monte_carlo, record_high = projection.models[1], projection.models[2]
    assert monte_carlo.targets is not None and record_high.targets is not None
    assert projection.consensus.targets is not None
    expected_fair = (monte_carlo.targets.fair + record_high.targets.fair) / 2
    assert abs(projection.consensus.targets.fair - expected_fair) <= Decimal("0.0001")


class MemoryRepository:
    def __init__(self, settings: ValuationSettings) -> None:
        self.settings = settings
        self.saves = 0

    async def get(self) -> ValuationSettings:
        return self.settings

    async def save(self, settings: ValuationSettings) -> None:
        self.settings = settings
        self.saves += 1


class MemoryPublisher:
    def __init__(self) -> None:
        self.events: list[DomainEvent] = []

    async def publish(self, event: DomainEvent) -> None:
        self.events.append(event)

    async def publish_all(self, events: Sequence[DomainEvent]) -> None:
        self.events.extend(events)


class FixedIds:
    def new_id(self) -> UUID:
        return uuid4()


INLINE = InlineComputeExecutor()
NOW = datetime(2026, 1, 8, 12, tzinfo=UTC)


def _command(repo: MemoryRepository, publisher: MemoryPublisher) -> UpdateValuationSettings:
    return UpdateValuationSettings(repo, publisher, FixedClock(NOW), FixedIds())


async def test_an_update_saves_and_publishes_the_changed_sections() -> None:
    repo, publisher = MemoryRepository(ValuationSettings()), MemoryPublisher()

    saved = await _command(repo, publisher)(thresholds=LabelThresholds(-10, 5))

    assert saved.settings_version == 1
    assert repo.settings == saved
    [event] = publisher.events
    assert isinstance(event, ValuationSettingsChanged)
    assert (event.settings_version, event.changed) == (1, ("thresholds",))
    assert event.occurred_at == NOW


async def test_an_update_changing_nothing_neither_saves_nor_publishes() -> None:
    repo, publisher = MemoryRepository(ValuationSettings()), MemoryPublisher()

    await _command(repo, publisher)(thresholds=LabelThresholds())

    assert repo.saves == 0 and publisher.events == []


async def test_an_invalid_update_saves_and_publishes_nothing() -> None:
    repo, publisher = MemoryRepository(ValuationSettings()), MemoryPublisher()
    only_mc = ModelWeights({m: Decimal(0) for m in ModelId if m is not ModelId.MONTE_CARLO})

    with pytest.raises(InvalidValueError):
        await _command(repo, publisher)(weights=only_mc)

    assert repo.saves == 0 and publisher.events == []


async def test_an_update_based_on_an_older_version_saves_and_publishes_nothing() -> None:
    repo, publisher = MemoryRepository(ValuationSettings(settings_version=3)), MemoryPublisher()

    with pytest.raises(StaleSettingsError):
        await _command(repo, publisher)(expected_version=2, thresholds=LabelThresholds(-10, 5))

    assert repo.saves == 0 and publisher.events == []


async def test_an_update_based_on_the_current_version_goes_through() -> None:
    repo, publisher = MemoryRepository(ValuationSettings(settings_version=3)), MemoryPublisher()

    saved = await _command(repo, publisher)(expected_version=3, thresholds=LabelThresholds(-10, 5))

    assert saved.settings_version == 4
