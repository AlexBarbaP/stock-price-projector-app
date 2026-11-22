"""import-linter contracts, generated from one definition.

The committed `[tool.importlinter]` block in pyproject.toml is rendered from `build_config` for the
real tree (a drift test keeps them equal); guard tests render the same contracts for a planted
package tree in a temp directory.

Module isolation: import-linter's `independence` contract would also forbid the allowed
`application.api` imports, so isolation is one `forbidden` contract per module with an
`ignore_imports` exemption for `<pkg>.<module>.** -> <pkg>.*.application.api`. Contracts only check
direct imports (`allow_indirect_imports`), because adapters legitimately reach modules through
`app.platform`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

MODULES = (
    "identity",
    "marketdata",
    "portfolio",
    "taxation",
    "valuation",
    "withdrawal",
    "notifications",
)

# Installed third-party packages the domain and shared kernel must never import. `yfinance` is
# not installed yet, so import-linter cannot see it; the AST import rule (rules.py) covers it.
EXTERNALS = (
    "fastapi",
    "starlette",
    "sqlalchemy",
    "pydantic",
    "pydantic_settings",
    "httpx",
    "requests",
    "alembic",
    "structlog",
)


def build_contracts(
    package: str, modules: tuple[str, ...], externals: tuple[str, ...]
) -> list[dict[str, Any]]:
    mods = [f"{package}.{m}" for m in modules]
    contracts: list[dict[str, Any]] = [
        {
            "name": "layers",
            "type": "layers",
            "layers": ["adapters", "application", "domain"],
            "containers": mods,
        },
        {
            "name": "domain-purity",
            "type": "forbidden",
            "source_modules": [f"{m}.domain" for m in mods],
            "forbidden_modules": [*externals, f"{package}.platform"],
            "allow_indirect_imports": True,
        },
        {
            "name": "application-boundaries",
            "type": "forbidden",
            "source_modules": [f"{m}.application" for m in mods],
            "forbidden_modules": ["fastapi", "starlette", f"{package}.platform"],
            "allow_indirect_imports": True,
        },
        {
            "name": "shared-kernel-purity",
            "type": "forbidden",
            "source_modules": [f"{package}.shared_kernel"],
            "forbidden_modules": [*externals, f"{package}.platform", *mods],
            "allow_indirect_imports": True,
        },
    ]
    for m in mods:
        contracts.append(
            {
                "name": f"module-isolation-{m.rsplit('.', 1)[1]}",
                "type": "forbidden",
                "source_modules": [m],
                "forbidden_modules": [o for o in mods if o != m],
                "ignore_imports": [f"{m}.** -> {package}.*.application.api"],
                "unmatched_ignore_imports_alerting": "none",
                "allow_indirect_imports": True,
            }
        )
    return contracts


def build_config(
    package: str,
    modules: tuple[str, ...] = MODULES,
    externals: tuple[str, ...] = EXTERNALS,
) -> dict[str, Any]:
    return {
        "root_packages": [package, *externals],
        "include_external_packages": True,
        "contracts": build_contracts(package, modules, externals),
    }


def _value(v: Any) -> str:
    return json.dumps(v)  # JSON scalars and string arrays are valid TOML


def render_toml(config: dict[str, Any], prefix: str = "tool.importlinter") -> str:
    lines = [f"[{prefix}]"]
    for key in ("root_packages", "include_external_packages"):
        lines.append(f"{key} = {_value(config[key])}")
    for contract in config["contracts"]:
        lines += ["", f"[[{prefix}.contracts]]"]
        lines += [f"{k} = {_value(v)}" for k, v in contract.items()]
    return "\n".join(lines) + "\n"


def run_lint_imports(cwd: Path, pythonpath: Path | None = None) -> subprocess.CompletedProcess[str]:
    """Run `lint-imports` in `cwd` (it reads pyproject.toml there)."""
    env = {**os.environ}
    if pythonpath is not None:
        env["PYTHONPATH"] = str(pythonpath)
    return subprocess.run(
        [sys.executable, "-c", "from importlinter.cli import lint_imports_command as c; c()"],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
