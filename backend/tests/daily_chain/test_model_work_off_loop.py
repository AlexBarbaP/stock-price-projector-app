"""Spec 12 ticket 10: model work runs off the event loop, so requests are served while the daily
chain, a settings rerun or a Lifetime snapshot refresh computes.

`ModelProbe` wraps every entry point of model computation (the model registry of a projection
and of a window valuation, the accuracy backtests, the GBM paths and withdrawal's combined value
series) and records whether each call ran on a thread with a running event loop.
"""

import asyncio
import threading
from collections.abc import AsyncIterator, Callable
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.valuation.application import project_symbol, simulate_gbm, window_valuations
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.models import ModelRunner
from app.valuation.domain.valuation_settings import ValuationSettings
from app.withdrawal.application import project_longevity
from tests.daily_chain.test_label_change_alert import ChainUnderTest
from tests.daily_chain.test_precompute_cache import SETTINGS, settings_document
from tests.daily_chain.test_whole_chain import NOV_25, WED_EVENING, Whole
from tests.support.daily_chain import WED, DailyChain

HELD_MODEL_TIMEOUT_SECONDS = 10.0
OVERLAPPING_REQUESTS = 5


def _on_loop() -> bool:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return False
    return True


class ModelProbe:
    """Records (entry point, ran on the event loop) for each call of model computation."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.calls: list[tuple[str, bool]] = []
        self._lock = threading.Lock()
        for module in (project_symbol, window_valuations):
            self._wrap_registry(monkeypatch, module)
        self._wrap(monkeypatch, project_symbol, "check_accuracy")
        self._wrap(monkeypatch, simulate_gbm, "simulate_gbm_paths")
        self._wrap(monkeypatch, project_longevity, "combined_value_series")

    def _record(self, name: str) -> None:
        with self._lock:
            self.calls.append((name, _on_loop()))

    def _wrap(self, monkeypatch: pytest.MonkeyPatch, module: Any, name: str) -> None:
        real: Callable[..., Any] = getattr(module, name)

        def probed(*args: Any, **kwargs: Any) -> Any:
            self._record(name)
            return real(*args, **kwargs)

        monkeypatch.setattr(module, name, probed)

    def _wrap_registry(self, monkeypatch: pytest.MonkeyPatch, module: Any) -> None:
        real: Callable[[ValuationSettings], dict[ModelId, ModelRunner]] = module.model_runners

        def probed(settings: ValuationSettings) -> dict[ModelId, ModelRunner]:
            def wrap(run: ModelRunner) -> ModelRunner:
                def counted(*args: Any) -> ModelResult:
                    self._record("model")
                    return run(*args)

                return counted

            return {m: wrap(r) for m, r in real(settings).items()}

        monkeypatch.setattr(module, "model_runners", probed)

    def entry_points(self) -> set[str]:
        return {name for name, _ in self.calls}

    def on_loop(self) -> list[str]:
        return [name for name, on_loop in self.calls if on_loop]


@pytest.fixture
async def chain(daily_chain: DailyChain) -> AsyncIterator[ChainUnderTest]:
    yield ChainUnderTest(daily_chain)


async def test_the_daily_chain_and_the_lifetime_refresh_run_no_model_on_the_event_loop(
    daily_chain: DailyChain, monkeypatch: pytest.MonkeyPatch
) -> None:
    whole = await Whole.build(daily_chain, real_reads=True)
    whole.provider(NOV_25, {})
    probe = ModelProbe(monkeypatch)

    await whole.chain.run_job(WED_EVENING)

    # Labels, precompute with backtests, the plan's window valuations and the Lifetime snapshot.
    assert probe.entry_points() == {
        "model",
        "check_accuracy",
        "simulate_gbm_paths",
        "combined_value_series",
    }
    assert probe.on_loop() == []


async def test_a_settings_rerun_runs_no_model_on_the_event_loop(
    chain: ChainUnderTest, logged_in_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = await chain.symbols(1)
    await chain.announced_tuesday(ids)
    doc = await settings_document(logged_in_client)
    doc["parameters"]["trend_channel_k"] = 2.0
    assert (await logged_in_client.put(SETTINGS, json=doc)).status_code == 200
    probe = ModelProbe(monkeypatch)

    await chain.chain.drain()

    assert {"model", "check_accuracy"} <= probe.entry_points()
    assert probe.on_loop() == []


class SlowModels:
    """The trend channel model is held until `release()` (a stand-in for a long projection);
    counts the calls in flight, so a test knows a request overlapped model work. A model held
    while the event loop is blocked can only time out, so `timed_out` proves a blocked loop
    without any wall-clock bound that load could trip."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.in_flight = 0
        self.calls = 0
        self.timed_out = False
        self._released = threading.Event()
        self._lock = threading.Lock()
        for module in (project_symbol, window_valuations):
            self._slow(monkeypatch, module)

    def _slow(self, monkeypatch: pytest.MonkeyPatch, module: Any) -> None:
        real: Callable[[ValuationSettings], dict[ModelId, ModelRunner]] = module.model_runners

        def slowed(settings: ValuationSettings) -> dict[ModelId, ModelRunner]:
            runners = real(settings)
            fast = runners[ModelId.TREND_CHANNEL]

            def slow(*args: Any) -> ModelResult:
                with self._lock:
                    self.in_flight += 1
                    self.calls += 1
                try:
                    if not self._released.wait(HELD_MODEL_TIMEOUT_SECONDS):
                        self.timed_out = True
                        self._released.set()  # later calls pass at once: a regression fails fast
                    return fast(*args)
                finally:
                    with self._lock:
                        self.in_flight -= 1

            return {**runners, ModelId.TREND_CHANNEL: slow}

        monkeypatch.setattr(module, "model_runners", slowed)

    def release(self) -> None:
        self._released.set()


async def test_a_request_during_a_long_precompute_is_not_delayed(
    chain: ChainUnderTest, monkeypatch: pytest.MonkeyPatch
) -> None:
    ids = await chain.symbols(1)
    await chain.wednesday()
    slow = SlowModels(monkeypatch)
    overlapped = 0

    async with AsyncClient(
        transport=ASGITransport(app=chain.chain.app), base_url="http://test"
    ) as client:
        recalculation = asyncio.create_task(chain.publish(chain.event(WED, ids)))
        while not recalculation.done():
            busy = slow.in_flight > 0
            assert (await client.get("/health/live")).status_code == 200
            overlapped += busy
            if overlapped >= OVERLAPPING_REQUESTS:
                slow.release()
            await asyncio.sleep(0.01)
        await recalculation

    assert slow.calls >= 1 + 6  # the label, then each sell-window preset
    assert overlapped >= OVERLAPPING_REQUESTS
    assert not slow.timed_out
