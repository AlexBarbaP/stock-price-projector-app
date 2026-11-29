"""The owner's time zone lives in a neutral application module, so a command never depends on a
query module for it (review 11-r1 N6)."""

from zoneinfo import ZoneInfo

from app.portfolio.application import owner_zone
from app.portfolio.application.commands import import_session
from app.portfolio.application.queries import performance


def test_the_import_session_command_takes_the_owner_zone_from_the_neutral_module() -> None:
    assert ZoneInfo("Europe/Amsterdam") == owner_zone.OWNER_ZONE
    assert import_session.OWNER_ZONE is owner_zone.OWNER_ZONE


def test_the_import_session_command_imports_no_query_module() -> None:
    source = open(import_session.__file__).read()  # noqa: SIM115
    assert "application.queries" not in source


def test_the_performance_query_uses_the_same_zone() -> None:
    assert performance.OWNER_ZONE is owner_zone.OWNER_ZONE
