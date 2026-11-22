import json
import logging
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from app.platform.app_factory import create_app
from app.platform.logging import redact_processor
from app.platform.settings import Settings
from tests.conftest import make_client


def _lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, Any]]:
    out = capsys.readouterr().out
    return [json.loads(line) for line in out.splitlines() if line.startswith("{")]


async def test_correlation_id_echoed_and_logged(
    postgres_url: str, capsys: pytest.CaptureFixture[str]
):
    async with make_client(Settings(db_password="test", database_url=postgres_url)) as c:
        r = await c.get("/api/v1/system/status", headers={"X-Correlation-ID": "abc-123"})
    assert r.headers["X-Correlation-ID"] == "abc-123"
    # httpx logs from the test client side, outside the server request context.
    lines = [line for line in _lines(capsys) if line.get("logger") != "httpx"]
    assert lines, "expected JSON log lines"
    assert all(line["correlation_id"] == "abc-123" for line in lines)


async def test_correlation_id_generated(postgres_url: str):
    async with make_client(Settings(db_password="test", database_url=postgres_url)) as c:
        r = await c.get("/health/live")
    assert len(r.headers["X-Correlation-ID"]) >= 16


def test_redaction_masks_secret_keys():
    event = {
        "event": "x",
        "password": "hunter2",
        "Authorization": "Bearer t",
        "nested": {"api_token": "zzz", "ok": 1},
        "cookie": "s=1",
        "keep": "fine",
    }
    out = redact_processor(None, "info", event)
    dumped = json.dumps(out)
    assert "hunter2" not in dumped and "Bearer t" not in dumped
    assert "zzz" not in dumped and "s=1" not in dumped
    assert out["keep"] == "fine" and out["nested"]["ok"] == 1


def test_redaction_masks_session_and_hash_keys():
    out = redact_processor(None, "info", {"session_id": "s-1", "password_hash": "h-1", "ok": 1})
    dumped = json.dumps(out)
    assert "s-1" not in dumped and "h-1" not in dumped and out["ok"] == 1


async def test_stdlib_logger_during_request_is_json_with_correlation_id(
    postgres_url: str, capsys: pytest.CaptureFixture[str]
):
    app = create_app(Settings(db_password="test", database_url=postgres_url))

    @app.get("/_stdlib")
    async def _stdlib() -> dict[str, str]:
        logging.getLogger("some.library").warning("from stdlib")
        logging.getLogger("uvicorn.error").warning("from uvicorn")
        return {}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        await c.get("/_stdlib?secret=1", headers={"X-Correlation-ID": "cid-9"})
    events = {line["event"]: line for line in _lines(capsys)}
    assert events["from stdlib"]["correlation_id"] == "cid-9"
    assert events["from uvicorn"]["correlation_id"] == "cid-9"
    assert "?" not in json.dumps(events["request"])
