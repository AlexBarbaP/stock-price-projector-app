"""Migration 0006: the stored relative weights become percentages totalling 100."""

import importlib.util
import json
from decimal import Decimal
from pathlib import Path
from types import ModuleType

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.valuation.domain.consensus import ModelWeights, consensus
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.valuation import TargetPrices

MIGRATION = (
    Path(__file__).parents[2] / "src/app/valuation/migrations/versions/0006_weights_as_percent.py"
)


def _migration() -> ModuleType:
    spec = importlib.util.spec_from_file_location("migration_0006", MIGRATION)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _convert(**weights: float) -> dict[str, str]:
    order = ("trend_channel", "monte_carlo", "record_high", "technical")
    converted = _migration().to_percentages({m: weights[m] for m in order})
    return {m: str(converted[m]) for m in order}


def test_equal_weights_give_the_remainder_to_the_first_largest():
    assert _convert(trend_channel=1, monte_carlo=1, record_high=1, technical=0) == {
        "trend_channel": "33.34",
        "monte_carlo": "33.33",
        "record_high": "33.33",
        "technical": "0.00",
    }


def test_a_set_that_already_rounds_to_100_gets_no_remainder():
    got = _convert(trend_channel=1, monte_carlo=2, record_high=2, technical=2)

    assert got == {
        "trend_channel": "14.29",
        "monte_carlo": "28.57",
        "record_high": "28.57",
        "technical": "28.57",
    }
    assert sum(Decimal(v) for v in got.values()) == Decimal("100.00")


def test_a_negative_remainder_is_taken_from_the_largest():
    got = _convert(trend_channel=1, monte_carlo=1, record_high=4, technical=0)

    assert got == {
        "trend_channel": "16.67",
        "monte_carlo": "16.67",
        "record_high": "66.66",
        "technical": "0.00",
    }


def test_the_consensus_for_a_fixed_input_is_unchanged_within_rounding():
    results = (
        ModelResult(ModelId.TREND_CHANNEL, TargetPrices(90.0, 100.0, 110.0), score=50.0),
        ModelResult(ModelId.MONTE_CARLO, TargetPrices(80.0, 100.0, 120.0)),
        ModelResult(ModelId.RECORD_HIGH, TargetPrices(70.0, 90.0, 130.0), score=10.0),
        ModelResult(ModelId.TECHNICAL, TargetPrices(95.0, 100.0, 105.0), score=-10.0),
    )
    old = ModelWeights(
        {
            ModelId.TREND_CHANNEL: 1,
            ModelId.MONTE_CARLO: 1,
            ModelId.RECORD_HIGH: 1,
            ModelId.TECHNICAL: 0,
        }
    )
    converted = _convert(trend_channel=1, monte_carlo=1, record_high=1, technical=0)
    new = ModelWeights({ModelId(m): Decimal(v) for m, v in converted.items()})

    before, after = consensus(results, old), consensus(results, new)

    assert before.targets is not None and after.targets is not None
    assert after.targets.fair == pytest.approx(before.targets.fair, abs=0.01)
    assert after.targets.low == pytest.approx(before.targets.low, abs=0.01)
    assert after.score == pytest.approx(before.score or 0, abs=0.01)


async def test_the_stored_document_is_converted_in_place(migrated_url: str):
    engine = create_async_engine(migrated_url)
    old = {"trend_channel": 1.0, "monte_carlo": 1.0, "record_high": 1.0, "technical": 0.0}
    async with engine.begin() as conn:
        await conn.execute(text("TRUNCATE valuation.valuation_settings"))
        await conn.execute(
            text(
                "INSERT INTO valuation.valuation_settings (id, settings_version, document) "
                "VALUES (true, 3, CAST(:doc AS jsonb))"
            ),
            {"doc": json.dumps({"target_source": None, "weights": old})},
        )
        await conn.run_sync(_migration().convert_stored_weights)
        row = (
            await conn.execute(
                text("SELECT settings_version, document FROM valuation.valuation_settings")
            )
        ).one()
        await conn.execute(text("TRUNCATE valuation.valuation_settings"))
    await engine.dispose()

    assert row.settings_version == 3
    assert {m: Decimal(str(w)) for m, w in row.document["weights"].items()} == {
        "trend_channel": Decimal("33.34"),
        "monte_carlo": Decimal("33.33"),
        "record_high": Decimal("33.33"),
        "technical": Decimal("0"),
    }
    assert row.document["target_source"] is None
