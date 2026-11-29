"""The owner's time zone lives in a neutral application module, so a command never depends on a
query module for it (review 11-r1 N6)."""

import ast
from importlib.util import resolve_name
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.portfolio.application import owner_zone
from app.portfolio.application.commands import import_session
from app.portfolio.application.queries import performance


def test_the_import_session_command_takes_the_owner_zone_from_the_neutral_module() -> None:
    assert ZoneInfo("Europe/Amsterdam") == owner_zone.OWNER_ZONE
    assert import_session.OWNER_ZONE is owner_zone.OWNER_ZONE


def test_the_import_session_command_imports_no_query_module() -> None:
    tree = ast.parse(Path(import_session.__file__).read_text())

    assert not _query_imports(tree, COMMANDS)


def _query_imports(tree: ast.Module, package: str) -> list[str]:
    """Every imported name under an `application.queries` package; relative imports are resolved
    against `package`."""
    return [name for name in _imported(tree, package) if ".application.queries" in name]


def _imported(tree: ast.Module, package: str) -> list[str]:
    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), package)
            names += [f"{base}.{a.name}" for a in node.names]
    return names


COMMANDS = "app.portfolio.application.commands"


@pytest.mark.parametrize(
    "source",
    [
        "from app.portfolio.application.queries import performance",
        "import app.portfolio.application.queries.performance",
        "from ..queries import performance",
        "from .. import queries",
        "from ..queries.performance import OWNER_ZONE",
    ],
)
def test_a_query_import_is_found_in_any_form(source: str) -> None:
    assert _query_imports(ast.parse(source), COMMANDS)


@pytest.mark.parametrize(
    "source", ["from .. import owner_zone", "from . import queries", "from .queries import x"]
)
def test_an_import_of_no_query_module_is_not_flagged(source: str) -> None:
    assert not _query_imports(ast.parse(source), COMMANDS)


def test_the_performance_query_uses_the_same_zone() -> None:
    assert performance.OWNER_ZONE is owner_zone.OWNER_ZONE
