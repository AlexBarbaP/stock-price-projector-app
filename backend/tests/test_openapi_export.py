import json
from pathlib import Path

from app.platform.openapi_export import render_openapi

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_committed_openapi_matches_generated():
    committed = (REPO_ROOT / "openapi.json").read_text()
    assert committed == render_openapi(), "openapi.json is stale: run `make codegen`"


def test_export_is_deterministic_and_formatted():
    text = render_openapi()
    assert text == render_openapi()
    assert text.endswith("}\n")
    assert text == json.dumps(json.loads(text), indent=2, sort_keys=True) + "\n"


def test_status_operation_is_typed_and_health_is_absent():
    spec = json.loads(render_openapi())
    assert spec["openapi"].startswith("3.1")
    assert not any(p.startswith("/health") for p in spec["paths"])
    op = spec["paths"]["/api/v1/system/status"]["get"]
    assert op["operationId"] == "getSystemStatus"
    schema = op["responses"]["200"]["content"]["application/json"]["schema"]
    assert schema == {"$ref": "#/components/schemas/SystemStatus"}
    props = spec["components"]["schemas"]["SystemStatus"]["properties"]
    assert props["database"]["enum"] == ["ready", "unavailable"]
