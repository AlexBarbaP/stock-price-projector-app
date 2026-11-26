"""Test support: counts which models `ProjectSymbol` actually runs."""

from typing import Any

import pytest

from app.valuation.application import project_symbol as project_symbol_module
from app.valuation.domain.model_result import ModelId, ModelResult
from app.valuation.domain.models import ModelRunner
from app.valuation.domain.valuation_settings import ValuationSettings


class CountingRunners:
    """Wraps the model registry of ProjectSymbol so a test sees which models actually ran."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.ran: list[ModelId] = []
        real = project_symbol_module.model_runners

        def counting(settings: ValuationSettings) -> dict[ModelId, ModelRunner]:
            def wrap(model: ModelId, run: ModelRunner) -> ModelRunner:
                def counted(*args: Any) -> ModelResult:
                    self.ran.append(model)
                    return run(*args)

                return counted

            return {m: wrap(m, r) for m, r in real(settings).items()}

        monkeypatch.setattr(project_symbol_module, "model_runners", counting)
