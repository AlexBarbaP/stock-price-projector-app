"""`collected_event_publishers()` matches the modules whose migrations create event tables."""

from pathlib import Path

from app.platform.app_factory import collected_event_publishers

APP = Path(__file__).resolve().parents[2] / "src" / "app"


def _modules_with_event_tables() -> set[str]:
    return {
        versions.parents[1].name
        for versions in APP.glob("*/migrations/versions")
        if any("create_event_tables" in f.read_text() for f in versions.glob("*.py"))
    }


def test_the_publisher_list_names_exactly_the_modules_with_event_tables():
    assert _modules_with_event_tables(), "the scan found no module; the path is wrong"
    assert set(collected_event_publishers()) == _modules_with_event_tables()
