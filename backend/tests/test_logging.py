import json

from app.platform.logging import redact_processor
from app.platform.settings import Settings
from tests.conftest import make_client


def _lines(capsys) -> list[dict]:
    out = capsys.readouterr().out
    return [json.loads(line) for line in out.splitlines() if line.startswith("{")]


async def test_correlation_id_echoed_and_logged(postgres_url, capsys):
    async with make_client(Settings(database_url=postgres_url)) as c:
        r = await c.get("/api/v1/system/status", headers={"X-Correlation-ID": "abc-123"})
    assert r.headers["X-Correlation-ID"] == "abc-123"
    lines = _lines(capsys)
    assert lines, "expected JSON log lines"
    assert all(line["correlation_id"] == "abc-123" for line in lines)


async def test_correlation_id_generated(postgres_url):
    async with make_client(Settings(database_url=postgres_url)) as c:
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
