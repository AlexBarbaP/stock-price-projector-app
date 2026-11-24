"""`collected_event_publishers()` matches the modules whose migrations create event tables."""

import ast
from pathlib import Path

from app.platform.app_factory import collected_event_publishers

APP = Path(__file__).resolve().parents[2] / "src" / "app"


def _modules_with_event_tables() -> set[str]:
    return {
        versions.parents[1].name
        for versions in APP.glob("*/migrations/versions")
        if any(_calls_create_event_tables(f) for f in versions.glob("*.py"))
    }


def _calls_create_event_tables(path: Path) -> bool:
    """True when the migration calls `create_event_tables(...)`; comments and imports do not."""
    return any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name | ast.Attribute)
        and (node.func.id if isinstance(node.func, ast.Name) else node.func.attr)
        == "create_event_tables"
        for node in ast.walk(ast.parse(path.read_text()))
    )


def test_the_publisher_list_names_exactly_the_modules_with_event_tables():
    assert _modules_with_event_tables(), "the scan found no module; the path is wrong"
    assert set(collected_event_publishers()) == _modules_with_event_tables()
