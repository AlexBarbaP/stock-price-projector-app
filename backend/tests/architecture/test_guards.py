"""Guard tests (W25): each architecture rule fails on a planted violation and names itself.

Violations are generated into a temp package tree (`fakeapp`), never into real modules.
"""

from pathlib import Path

import pytest

from tests.architecture import context_map, rules
from tests.architecture.contracts import build_config, render_toml, run_lint_imports

MODS = ("alpha", "beta")
PKG = "fakeapp"
KERNEL = {n: "" for n in rules.KERNEL_FILES}
KERNEL["__init__.py"] = "__all__ = " + repr(sorted(rules.KERNEL_EXPORTS)) + "\n"


def make_tree(tmp_path: Path, files: dict[str, str] | None = None) -> Path:
    """A clean package tree with two modules and a valid kernel, plus extra/overriding files."""
    root = tmp_path / PKG
    layout: dict[str, str] = {"__init__.py": "", "platform/__init__.py": ""}
    for k, v in KERNEL.items():
        layout[f"shared_kernel/{k}"] = v
    for m in MODS:
        layout[f"{m}/__init__.py"] = ""
        for layer in ("domain", "application", "adapters"):
            layout[f"{m}/{layer}/__init__.py"] = ""
        layout[f"{m}/adapters/outbound/__init__.py"] = ""
        layout[f"{m}/adapters/inbound/__init__.py"] = ""
        layout[f"{m}/application/api.py"] = "X = 1\n"
        layout[f"{m}/adapters/outbound/database.py"] = f'SCHEMA = "{m}"\n'
    layout.update(files or {})
    for rel, text in layout.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


def test_clean_tree_passes_every_rule(tmp_path: Path) -> None:
    root = make_tree(tmp_path)
    for rule in (
        rules.check_pure_domain_imports,
        rules.check_no_clock_or_randomness,
        rules.check_shared_kernel_allowlist,
        rules.check_no_float_in_money_types,
        rules.check_no_cross_schema_references,
        rules.check_cqrs_lite,
        rules.check_no_public_setters,
    ):
        assert rule(root) == [], rule.__name__


# --- import-linter contracts -------------------------------------------------------------------


def lint(tmp_path: Path, files: dict[str, str]) -> tuple[int, str]:
    make_tree(tmp_path, files)
    config = build_config(PKG, MODS)
    (tmp_path / "pyproject.toml").write_text(render_toml(config))
    result = run_lint_imports(tmp_path, pythonpath=tmp_path)
    return result.returncode, result.stdout + result.stderr


def test_import_linter_passes_on_clean_fixture(tmp_path: Path) -> None:
    code, out = lint(
        tmp_path, {"alpha/application/uses_beta.py": f"import {PKG}.beta.application.api\n"}
    )
    assert code == 0, out


@pytest.mark.parametrize(
    ("contract", "files"),
    [
        ("layers", {"alpha/domain/bad.py": f"import {PKG}.alpha.adapters.outbound.database\n"}),
        (
            "layers",
            {"alpha/application/bad.py": f"import {PKG}.alpha.adapters.outbound.database\n"},
        ),
        ("domain-purity", {"alpha/domain/bad.py": "import sqlalchemy\n"}),
        ("domain-purity", {"alpha/domain/bad.py": f"import {PKG}.platform\n"}),
        ("application-boundaries", {"alpha/application/bad.py": "import fastapi\n"}),
        ("shared-kernel-purity", {"shared_kernel/money.py": "import pydantic\n"}),
        ("shared-kernel-purity", {"shared_kernel/money.py": f"import {PKG}.alpha.domain\n"}),
        ("module-isolation-alpha", {"alpha/application/bad.py": f"import {PKG}.beta.domain\n"}),
        (
            "module-isolation-alpha",
            {"alpha/adapters/outbound/bad.py": f"import {PKG}.beta.adapters.outbound.database\n"},
        ),
    ],
)
def test_import_linter_fails_on_planted_violation(
    tmp_path: Path, contract: str, files: dict[str, str]
) -> None:
    code, out = lint(tmp_path, files)
    assert code != 0
    assert f"{contract} BROKEN" in out


# --- pytest rules ------------------------------------------------------------------------------


def test_pure_domain_imports_bites_on_yfinance_and_kernel_module_import(tmp_path: Path) -> None:
    root = make_tree(
        tmp_path,
        {
            "alpha/domain/bad.py": "import yfinance\nfrom fastapi import FastAPI\n",
            "shared_kernel/money.py": f"from {PKG}.beta import x\n",
            "beta/domain/ok.py": f"import {PKG}.shared_kernel\n",
        },
    )
    found = rules.check_pure_domain_imports(root)
    assert len(found) == 3
    assert any("yfinance" in f for f in found)
    assert any("shared_kernel/money.py" in f and "beta" in f for f in found)


def test_yfinance_import_outside_marketdata_adapters_is_flagged(tmp_path: Path) -> None:
    root = make_tree(
        tmp_path,
        {
            "marketdata/adapters/outbound/yahoo.py": "import yfinance\n",
            "marketdata/application/bad.py": "import yfinance as yf\n",
            "alpha/adapters/bad.py": "from yfinance import Ticker\n",
        },
    )
    found = rules.check_yfinance_only_in_marketdata_adapters(root)
    assert len(found) == 2
    assert not any("outbound/yahoo.py" in f for f in found)


@pytest.mark.parametrize(
    "source",
    [
        "from datetime import datetime\nx = datetime.now()\n",
        "import datetime\nx = datetime.datetime.utcnow()\n",
        "from datetime import date\nx = date.today()\n",
        "import time\nx = time.time()\n",
        "import random\n",
        "import secrets\n",
        "import uuid\nx = uuid.uuid4()\n",
        "from uuid import uuid7\nx = uuid7()\n",
        "import numpy as np\nrng = np.random.default_rng(1)\n",
        "import numpy\nnumpy.random.seed(1)\n",
        "from numpy.random import default_rng\nrng = default_rng()\n",
        "from numpy.random import seed\nseed(1)\n",
        "from numpy import random\nrandom.seed(1)\n",
        "import numpy as np\nx = np.random.normal(0.0, 1.0)\n",
        "import numpy as np\nx = np.random.rand(3)\n",
        "import numpy\nx = numpy.random.standard_normal(3)\n",
        "from numpy.random import normal\nx = normal()\n",
    ],
)
def test_clock_and_randomness_rule_bites(tmp_path: Path, source: str) -> None:
    root = make_tree(tmp_path, {"alpha/domain/bad.py": source})
    assert rules.check_no_clock_or_randomness(root) != []


def test_clock_rule_ignores_clock_port_use(tmp_path: Path) -> None:
    src = "def f(clock) -> object:\n    return clock.now()\n"
    root = make_tree(tmp_path, {"alpha/domain/ok.py": src})
    assert rules.check_no_clock_or_randomness(root) == []


def test_clock_rule_allows_a_passed_in_numpy_generator(tmp_path: Path) -> None:
    src = (
        "import numpy as np\n"
        "def f(rng: np.random.Generator) -> float:\n"
        "    return float(rng.standard_normal())\n"
    )
    root = make_tree(tmp_path, {"alpha/domain/ok.py": src})
    assert rules.check_no_clock_or_randomness(root) == []


def test_kernel_allowlist_bites_on_extra_file_and_export(tmp_path: Path) -> None:
    root = make_tree(
        tmp_path,
        {
            "shared_kernel/percentage.py": "",
            "shared_kernel/__init__.py": '__all__ = ["Money", "Percentage"]\n',
        },
    )
    found = rules.check_shared_kernel_allowlist(root)
    assert "unexpected kernel file percentage.py" in found
    assert "unexpected kernel export Percentage" in found
    assert "missing kernel export Currency" in found


def test_no_float_rule_bites_but_allows_boundary(tmp_path: Path) -> None:
    root = make_tree(
        tmp_path,
        {
            "shared_kernel/money.py": "def add(x: float) -> float: ...\nclass M:\n    v: float\n",
            "shared_kernel/rounding.py": "def from_model_float(x: float) -> int: ...\n",
        },
    )
    found = rules.check_no_float_in_money_types(root)
    assert len(found) == 3
    assert all("rounding.py" not in f for f in found)


@pytest.mark.parametrize(
    ("path", "source"),
    [
        (
            "alpha/adapters/outbound/models.py",
            'from sqlalchemy import ForeignKey\nc = ForeignKey("beta.things.id")\n',
        ),
        ("alpha/adapters/outbound/models.py", '__table_args__ = {"schema": "beta"}\n'),
        ("alpha/adapters/outbound/models.py", 'T = Table("x", m, schema="beta")\n'),
        ("alpha/migrations/versions/0002.py", 'op.execute("INSERT INTO beta.things VALUES (1)")\n'),
        ("alpha/migrations/versions/0002.py", 'op.execute(\'ALTER TABLE "beta"."things" ...\')\n'),
        ("alpha/adapters/outbound/database.py", 'SCHEMA = "beta"\n'),
    ],
)
def test_cross_schema_rule_bites(tmp_path: Path, path: str, source: str) -> None:
    root = make_tree(tmp_path, {path: source})
    assert rules.check_no_cross_schema_references(root) != []


def test_cross_schema_rule_allows_own_schema(tmp_path: Path) -> None:
    src = (
        'c = ForeignKey("things.id")\nop.execute("CREATE SCHEMA alpha.x")\n'
        'T = Table(schema="alpha")\n'
    )
    root = make_tree(tmp_path, {"alpha/adapters/outbound/models.py": src})
    assert rules.check_no_cross_schema_references(root) == []


def test_cqrs_lite_bites_on_repository_import_in_queries(tmp_path: Path) -> None:
    root = make_tree(
        tmp_path,
        {
            "alpha/application/queries/list_things.py": (
                f"from {PKG}.alpha.application.ports.repositories import R\n"
            )
        },
    )
    found = rules.check_cqrs_lite(root)
    assert len(found) == 1
    assert "queries/list_things.py" in found[0]


@pytest.mark.parametrize(
    "source",
    [
        (
            "class A:\n    @property\n    def x(self) -> int: ...\n"
            "    @x.setter\n    def x(self, v: int) -> None: ...\n"
        ),
        "from dataclasses import dataclass\n@dataclass\nclass A:\n    x: int\n",
        "from dataclasses import dataclass\n@dataclass(frozen=False)\nclass A:\n    x: int\n",
        "class A:\n    def rename(self, n: str) -> None:\n        self.name = n\n",
        "class A:\n    def grow(self) -> None:\n        self.size += 1\n",
    ],
)
def test_public_setter_rule_bites(tmp_path: Path, source: str) -> None:
    root = make_tree(tmp_path, {"alpha/domain/agg.py": source})
    assert rules.check_no_public_setters(root) != []


def test_public_setter_rule_allows_frozen_and_private_state(tmp_path: Path) -> None:
    src = (
        "from dataclasses import dataclass\n"
        "@dataclass(frozen=True, slots=True)\nclass V:\n    x: int\n"
        "class A:\n    def __init__(self) -> None:\n        self.id = 1\n"
        "    def bump(self) -> None:\n        self._n = 2\n"
    )
    root = make_tree(tmp_path, {"alpha/domain/agg.py": src})
    assert rules.check_no_public_setters(root) == []


# --- context map edges ---------------------------------------------------------------------------

SUBSCRIBER_FILE = (
    f"from {PKG}.alpha.application.api import Recorded, TransactionEdited\n"
    f"from {PKG}.ports.events import EventDeadLettered, subscribe, subscribe_many\n"
    "def subscriptions():\n"
    "    return [\n"
    '        subscribe(Recorded, "beta.on_recorded", "beta", h),\n'
    "        *[\n"
    '            subscribe_many(t, "beta.on_" + n, "beta", h)\n'
    '            for t, n in ((TransactionEdited, "edited"),)\n'
    "        ],\n"
    '        subscribe(EventDeadLettered, "beta.on_dead", "beta", h),\n'
    "    ]\n"
)
EVENT_CLASSES = "class Recorded: ...\nclass TransactionEdited: ...\n"
EVENT_TABLES = "def upgrade():\n    create_event_tables('x')\n"
MAP_HEAD = "# Map\n\n```mermaid\nflowchart LR\n    alpha[A]\n    beta[B]\n"
MAP_EDGES = [
    '    alpha -- "Recorded / Edited (annotation)" --> beta',
    '    alpha -. "EventDeadLettered" .-> beta',
]
EXPAND = {"Edited": "TransactionEdited"}


def planted_map(tmp_path: Path, edges: list[str]) -> Path:
    path = tmp_path / "context-map.md"
    path.write_text(MAP_HEAD + "\n".join(edges) + "\n```\n\nProse.\n")
    return path


def context_map_tree(tmp_path: Path) -> Path:
    return make_tree(
        tmp_path,
        {
            "beta/adapters/inbound/events.py": SUBSCRIBER_FILE,
            "alpha/domain/events.py": EVENT_CLASSES,
            "alpha/migrations/versions/0002.py": EVENT_TABLES,
            "beta/migrations/versions/0002.py": EVENT_TABLES,
        },
    )


def test_context_map_matching_edges_pass(tmp_path: Path) -> None:
    root = context_map_tree(tmp_path)
    assert context_map.check_context_map_edges(root, planted_map(tmp_path, MAP_EDGES), EXPAND) == []


def test_context_map_edge_removed_from_map_is_named(tmp_path: Path) -> None:
    root = context_map_tree(tmp_path)
    found = context_map.check_context_map_edges(root, planted_map(tmp_path, MAP_EDGES[:1]), EXPAND)
    assert len(found) == 1
    assert "alpha" in found[0] and "EventDeadLettered" in found[0] and "beta" in found[0]
    assert "not in the map" in found[0]


def test_context_map_extra_edge_in_map_is_named(tmp_path: Path) -> None:
    root = context_map_tree(tmp_path)
    edges = [*MAP_EDGES, '    beta -- "Ghost" --> alpha']
    found = context_map.check_context_map_edges(root, planted_map(tmp_path, edges), EXPAND)
    assert len(found) == 1
    assert "Ghost" in found[0] and "beta" in found[0] and "alpha" in found[0]
    assert "no subscription" in found[0]


def test_context_map_abbreviation_comes_from_the_table(tmp_path: Path) -> None:
    root = context_map_tree(tmp_path)
    found = context_map.check_context_map_edges(root, planted_map(tmp_path, MAP_EDGES), {})
    assert len(found) == 2
    assert all("Edited" in f for f in found)


def test_context_map_self_edges_are_ignored(tmp_path: Path) -> None:
    root = context_map_tree(tmp_path)
    edges = [*MAP_EDGES, '    beta -- "Own (own handler)" --> beta']
    assert context_map.check_context_map_edges(root, planted_map(tmp_path, edges), EXPAND) == []


def _check(tmp_path: Path, files: dict[str, str], edges: list[str] | None = None) -> list[str]:
    base = {
        "alpha/domain/events.py": EVENT_CLASSES,
        "alpha/migrations/versions/0002.py": EVENT_TABLES,
        "beta/migrations/versions/0002.py": EVENT_TABLES,
    }
    root = make_tree(tmp_path, {**base, **files})
    return context_map.check_context_map_edges(root, planted_map(tmp_path, edges or []), EXPAND)


def _sub(import_line: str, call: str) -> dict[str, str]:
    return {"beta/adapters/inbound/events.py": f"{import_line}\n{call}\n"}


def test_context_map_publisher_is_the_defining_module_through_a_re_export(tmp_path: Path) -> None:
    files = {
        **_sub(
            f"from {PKG}.beta.application.api import Recorded",
            'subscribe(Recorded, "b", "beta", h)',
        ),
        "beta/application/api.py": f"from {PKG}.alpha.application.api import Recorded\n",
        "alpha/application/api.py": f"from {PKG}.alpha.domain.events import Recorded\n",
    }
    found = _check(tmp_path, files, ['    alpha -- "Recorded" --> beta'])
    assert found == []
    found = _check(tmp_path / "x", files, [])
    assert found == ["alpha --Recorded--> beta: subscribed in code, not in the map"]


def test_context_map_event_without_a_definition_is_a_problem(tmp_path: Path) -> None:
    files = _sub(
        f"from {PKG}.alpha.application.api import Ghost", 'subscribe(Ghost, "b", "beta", h)'
    )
    found = _check(tmp_path, files)
    assert len(found) == 1 and "Ghost" in found[0] and "no definition" in found[0]


def test_context_map_event_defined_twice_is_a_problem(tmp_path: Path) -> None:
    files = {
        **_sub(
            f"from {PKG}.alpha.application.api import Recorded",
            'subscribe(Recorded, "b", "beta", h)',
        ),
        "beta/domain/events.py": "class Recorded: ...\n",
    }
    found = _check(tmp_path, files)
    assert len(found) == 1 and "Recorded" in found[0] and "more than one" in found[0]


@pytest.mark.parametrize("call", ["events.subscribe", "ports.events.subscribe_many"])
def test_context_map_attribute_subscribe_calls_are_collected(tmp_path: Path, call: str) -> None:
    files = _sub(
        f"from {PKG}.alpha.application.api import Recorded", f'{call}(Recorded, "b", "beta", h)'
    )
    assert _check(tmp_path, files) == [
        "alpha --Recorded--> beta: subscribed in code, not in the map"
    ]


def test_context_map_attribute_subscribe_without_readable_event_is_a_problem(
    tmp_path: Path,
) -> None:
    found = _check(tmp_path, _sub("", 'events.subscribe(event_type=E, name="b")'))
    assert len(found) == 1 and "cannot tell" in found[0]


def test_context_map_aliased_import_reports_the_real_event_name(tmp_path: Path) -> None:
    files = _sub(
        f"from {PKG}.alpha.application.api import Recorded as R", 'subscribe(R, "b", "beta", h)'
    )
    assert _check(tmp_path, files) == [
        "alpha --Recorded--> beta: subscribed in code, not in the map"
    ]


def test_context_map_loop_value_that_is_not_imported_is_a_problem(tmp_path: Path) -> None:
    call = 'for t, n in ((Local, "a"),):\n    subscribe(t, n, "beta", h)'
    found = _check(tmp_path, _sub("class Local: ...", call))
    assert len(found) == 1 and "cannot tell" in found[0]


def test_context_map_unrecognised_edge_syntax_is_a_problem(tmp_path: Path) -> None:
    found = _check(tmp_path, {}, ['    alpha -->|"Recorded"| beta'])
    assert len(found) == 1 and "alpha" in found[0] and "edge syntax" in found[0]


def test_context_map_code_side_self_subscription_is_ignored(tmp_path: Path) -> None:
    files = _sub(f"from {PKG}.beta.application.api import Own", 'subscribe(Own, "b", "beta", h)')
    files["beta/domain/events.py"] = "class Own: ...\n"
    assert _check(tmp_path, files) == []
