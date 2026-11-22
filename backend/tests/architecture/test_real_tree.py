"""The architecture rules on the real source tree. Each rule is its own test."""

import tomllib
from pathlib import Path

from tests.architecture import rules
from tests.architecture.contracts import build_config, render_toml, run_lint_imports

BACKEND = Path(__file__).resolve().parents[2]
ROOT = BACKEND / "src" / "app"


def test_import_linter_contracts_hold() -> None:
    result = run_lint_imports(BACKEND)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "11 kept, 0 broken" in result.stdout


def test_committed_contracts_match_generated() -> None:
    committed = tomllib.loads((BACKEND / "pyproject.toml").read_text())["tool"]["importlinter"]
    generated = tomllib.loads(render_toml(build_config("app")))["tool"]["importlinter"]
    assert committed == generated


def test_modules_found() -> None:
    assert [m.name for m in rules.modules(ROOT)] == sorted(
        [
            "identity",
            "marketdata",
            "portfolio",
            "taxation",
            "valuation",
            "withdrawal",
            "notifications",
        ]
    )


def test_domain_and_kernel_import_no_frameworks() -> None:
    assert rules.check_pure_domain_imports(ROOT) == []


def test_no_clock_or_randomness_in_domain_and_kernel() -> None:
    assert rules.check_no_clock_or_randomness(ROOT) == []


def test_shared_kernel_matches_allowlist() -> None:
    assert rules.check_shared_kernel_allowlist(ROOT) == []


def test_no_float_in_money_types() -> None:
    assert rules.check_no_float_in_money_types(ROOT) == []


def test_no_cross_schema_references() -> None:
    assert rules.check_no_cross_schema_references(ROOT) == []


def test_query_side_does_not_import_repositories() -> None:
    assert rules.check_cqrs_lite(ROOT) == []


def test_no_public_setters_in_domain() -> None:
    assert rules.check_no_public_setters(ROOT) == []
