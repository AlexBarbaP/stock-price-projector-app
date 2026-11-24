from pathlib import Path

import pytest

from app.platform.migrate import MODULES
from tools.new_module import ModuleExistsError, generate_module

APP_DIR = Path(__file__).parent.parent / "src" / "app"
EXPECTED = [
    "identity",
    "marketdata",
    "portfolio",
    "taxation",
    "valuation",
    "withdrawal",
    "notifications",
]


def tree(root: Path) -> dict[str, str]:
    return {
        str(p.relative_to(root)): p.read_text()
        for p in sorted(root.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }


def test_all_seven_modules_in_fixed_order():
    assert list(MODULES) == EXPECTED


@pytest.mark.parametrize("name", EXPECTED)
def test_committed_module_matches_generator_output(name: str, tmp_path: Path):
    """Every template file is committed unchanged; modules may add their own files beside them.

    The published interface (`application/api.py`) is the one template file a module fills in:
    the template itself says "Replace the placeholder".
    """
    generate_module(name, tmp_path)
    generated = tree(tmp_path / name)
    assert "application/api.py" in generated
    generated.pop("application/api.py")
    committed = tree(APP_DIR / name)
    assert "application/api.py" in committed
    assert {path: committed.get(path) for path in generated} == generated


def test_layout_is_hexagonal_with_migrations(tmp_path: Path):
    generate_module("identity", tmp_path)
    base = tmp_path / "identity"
    for rel in [
        "domain",
        "application/ports/inbound",
        "application/ports/outbound",
        "adapters/inbound",
        "adapters/outbound",
        "migrations/versions",
    ]:
        assert (base / rel).is_dir(), rel
    for rel in ["application/api.py", "migrations/env.py", "migrations/script.py.mako"]:
        assert (base / rel).is_file(), rel


def test_trees_identical_modulo_module_name(tmp_path: Path):
    def normalised(name: str) -> dict[str, str]:
        generate_module(name, tmp_path)
        return {
            k.replace(name, "X"): v.replace(name, "x").replace(name.capitalize(), "X")
            for k, v in tree(tmp_path / name).items()
        }

    assert normalised("identity") == normalised("valuation") == normalised("notifications")


def test_refuses_to_overwrite_existing_module(tmp_path: Path):
    generate_module("identity", tmp_path)
    marker = tmp_path / "identity" / "domain" / "__init__.py"
    marker.write_text("edited")
    with pytest.raises(ModuleExistsError):
        generate_module("identity", tmp_path)
    assert marker.read_text() == "edited"


def test_rejects_invalid_module_name(tmp_path: Path):
    with pytest.raises(ValueError):
        generate_module("Bad-Name", tmp_path)
