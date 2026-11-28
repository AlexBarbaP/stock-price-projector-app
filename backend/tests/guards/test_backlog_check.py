"""Hard-stop and role checks on a task diff: `scripts/backlog_check.py` (spec 00e, ticket 03).

Each test builds a throwaway repository (main holds a fixture spec, stack PRD, guard config,
pyproject, package.json and an additive migration), commits a change on a task branch and runs the
real script through its command line. Table-driven: every rule bites and its near miss passes.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts" / "backlog_check.py"
SPEC = "07"
TASK = "02"
MIGRATION = "backend/src/app/portfolio/migrations/versions/0002_holdings.py"

SPEC_TEXT = (
    "# Spec 07\n\nThe importer parses files with `python-dateutil` and shows a `Sparkline`.\n"
)
PRD_TEXT = (
    "# Stack\n\nnumpy, pandas for models; httpx for calls; @tanstack/react-query on the web.\n"
)
GUARD_CONFIG = {
    "network_allowlist": {
        "_doc": "Hosts sandboxed commands may reach.",
        "groups": {"pypi": ["pypi.org"], "yahoo": ["query1.finance.yahoo.com"]},
    }
}
PYPROJECT = """\
[project]
name = "app"
dependencies = [
    "fastapi>=0.120",  # web
    "httpx==0.28.1",
]

[project.optional-dependencies]
extra = ["structlog>=25"]

[dependency-groups]
dev = [
    "pytest>=8",
    {include-group = "lint"},
]
lint = ["ruff>=0.14"]

[tool.uv]
dev-dependencies = ["pyright>=1.1"]

[tool.ruff]
line-length = 100
"""
PACKAGE_JSON: dict[str, Any] = {
    "name": "web",
    "dependencies": {"react": "19.2.0"},
    "devDependencies": {"vitest": "4.0.0"},
}
MIGRATION_HEAD = '''\
"""holdings

Revision ID: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.create_table("holding", sa.Column("id", sa.Integer(), primary_key=True), schema="portfolio")
'''
MIGRATION_TAIL = """

def downgrade() -> None:
    op.drop_table("holding", schema="portfolio")
    op.execute("DELETE FROM portfolio.audit")
"""


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(cwd), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return result.stdout.strip()


def write(root: Path, path: str, text: str) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)


def run(cwd: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    lines = result.stdout.strip().splitlines()
    assert lines, f"no JSON on stdout; stderr: {result.stderr}"
    return result.returncode, json.loads(lines[-1])


def check(root: Path, role: str = "implementer", *extra: str) -> tuple[int, dict[str, Any]]:
    return run(root, "check", SPEC, TASK, "--role", role, "--worktree", str(root), *extra)


def commit(root: Path, message: str = "change") -> None:
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = (tmp_path / "main-repo").resolve()
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    git(root, "config", "commit.gpgsign", "false")
    write(root, f"docs/specs/{SPEC}-demo.md", SPEC_TEXT)
    write(root, "docs/specs/08-other.md", "# Other\n\nleftpad\n")
    write(root, "docs/prd/4-technology-stack-prd.md", PRD_TEXT)
    write(root, ".claude/hooks/guard-config.json", json.dumps(GUARD_CONFIG, indent=2) + "\n")
    write(root, "backend/pyproject.toml", PYPROJECT)
    write(root, "frontend/package.json", json.dumps(PACKAGE_JSON, indent=2) + "\n")
    write(root, MIGRATION, MIGRATION_HEAD + MIGRATION_TAIL)
    write(
        root,
        "backend/src/app/portfolio/client.py",
        "BASE = 'https://query1.finance.yahoo.com/v8'\n",
    )
    write(root, ".gitignore", ".backlog/\n.worktrees/\n")
    commit(root, "seed")
    git(root, "checkout", "-q", "-b", f"task/{SPEC}-{TASK}-demo")
    return root


def edit_migration(root: Path, upgrade_lines: str) -> None:
    write(root, MIGRATION, MIGRATION_HEAD + upgrade_lines + MIGRATION_TAIL)


def edit_pyproject(root: Path, old: str, new: str) -> None:
    path = root / "backend/pyproject.toml"
    text = path.read_text()
    assert old in text
    path.write_text(text.replace(old, new))


def edit_package(root: Path, section: str, name: str, version: str = "1.0.0") -> None:
    data = json.loads((root / "frontend/package.json").read_text())
    data.setdefault(section, {})[name] = version
    write(root, "frontend/package.json", json.dumps(data, indent=2) + "\n")


def edit_allowlist(root: Path, host: str) -> None:
    config = json.loads(json.dumps(GUARD_CONFIG))
    config["network_allowlist"]["groups"]["pypi"].append(host)
    write(root, ".claude/hooks/guard-config.json", json.dumps(config, indent=2) + "\n")


def kinds(payload: dict[str, Any]) -> list[str]:
    return [stop["kind"] for stop in payload["hard_stops"]]


# --- destructive migrations ----------------------------------------------------------------

DESTRUCTIVE = [
    ("drop_table", '    op.drop_table("old", schema="portfolio")\n'),
    ("drop_column", '    op.drop_column("holding", "note", schema="portfolio")\n'),
    ("rename_table", '    op.rename_table("holding", "position", schema="portfolio")\n'),
    ("batch drop_column", '    with op.batch_alter_table("h") as b:\n        b.drop_column("x")\n'),
    (
        "alter_column rename",
        '    op.alter_column(\n        "holding",\n        "note",\n'
        '        new_column_name="memo",\n    )\n',
    ),
    ("execute UPDATE", "    op.execute(\"UPDATE portfolio.holding SET note = ''\")\n"),
    ("execute DELETE", "    op.execute(sa.text('delete from portfolio.holding'))\n"),
    ("f-string UPDATE", '    op.execute(f"UPDATE {SCHEMA}.lots SET qty = 0")\n'),
    ("concatenated UPDATE", '    op.execute("UPDATE " + SCHEMA + ".x SET a=1")\n'),
    ("alter_column type", '    op.alter_column("holding", "qty", type_=sa.Numeric(18, 6))\n'),
    ("execute TRUNCATE", '    op.execute("TRUNCATE portfolio.holding")\n'),
    (
        "execute ALTER TYPE",
        '    op.execute(\n        """\n        ALTER TABLE portfolio.holding\n'
        '        ALTER COLUMN qty TYPE numeric(18, 6)\n        """\n    )\n',
    ),
    (
        "SQL in a variable",
        '    sql = "UPDATE portfolio.holding SET qty = 0"\n    op.execute(sql)\n',
    ),
    ("raw DROP TABLE", '    op.execute("DROP TABLE portfolio.old")\n'),
]

ADDITIVE = [
    (
        "add_column",
        '    op.add_column("holding", sa.Column("note", sa.Text()), schema="portfolio")\n',
    ),
    (
        "create_index",
        '    op.create_index("ix_holding_note", "holding", ["note"], schema="portfolio")\n',
    ),
    ("alter_column nullable", '    op.alter_column("holding", "note", nullable=True)\n'),
    (
        "ON DELETE in DDL",
        '    op.execute("CREATE TABLE portfolio.lot (id int REFERENCES portfolio.holding '
        'ON DELETE CASCADE ON UPDATE CASCADE)")\n',
    ),
    (
        "comment mentions update",
        "    # update the docs later; drop_table is not called\n    pass\n",
    ),
]


@pytest.mark.parametrize(("name", "lines"), DESTRUCTIVE, ids=[n for n, _ in DESTRUCTIVE])
def test_destructive_migration_bites(repo: Path, name: str, lines: str) -> None:
    edit_migration(repo, lines)
    commit(repo)
    code, payload = check(repo)
    assert code == 1, (name, payload)
    assert kinds(payload) == ["destructive-migration"]
    assert payload["hard_stops"][0]["file"] == MIGRATION


@pytest.mark.parametrize(("name", "lines"), ADDITIVE, ids=[n for n, _ in ADDITIVE])
def test_additive_migration_passes(repo: Path, name: str, lines: str) -> None:
    edit_migration(repo, lines)
    commit(repo)
    code, payload = check(repo)
    assert (code, payload["hard_stops"]) == (0, []), name


def test_new_additive_migration_with_drop_in_downgrade_passes(repo: Path) -> None:
    text = MIGRATION_HEAD.replace("0002", "0003").replace("holding", "lot") + MIGRATION_TAIL
    write(repo, "backend/src/app/portfolio/migrations/versions/0003_lots.py", text)
    commit(repo)
    assert check(repo)[0] == 0


def test_destructive_migration_in_a_path_with_a_space_bites(repo: Path) -> None:
    path = "backend/src/app/portfolio/migrations/versions/0003 drop lots.py"
    write(
        repo, path, 'from alembic import op\n\n\ndef upgrade() -> None:\n    op.drop_table("lot")\n'
    )
    commit(repo)
    code, payload = check(repo)
    assert code == 1
    assert [(s["kind"], s["file"], s["line"]) for s in payload["hard_stops"]] == [
        ("destructive-migration", path, 5)
    ]


def test_user_submodule_log_config_does_not_misattribute_lines(repo: Path) -> None:
    git(repo, "config", "diff.submodule", "log")
    sha = "1" * 40
    git(repo, "update-index", "--add", "--cacheinfo", f"160000,{sha},backend/aaa-sub")
    edit_migration(repo, '    op.drop_table("lot")\n')
    commit(repo)
    code, payload = check(repo)
    assert code == 1
    assert [(s["kind"], s["file"]) for s in payload["hard_stops"]] == [
        ("destructive-migration", MIGRATION)
    ]


def test_drop_outside_a_migrations_directory_passes(repo: Path) -> None:
    write(repo, "backend/tools/cleanup.py", 'op.drop_table("x")\nSQL = "DELETE FROM x"\n')
    commit(repo)
    assert check(repo)[0] == 0


def test_destructive_line_already_on_main_does_not_bite(repo: Path) -> None:
    edit_migration(repo, '    op.drop_table("old")\n')
    commit(repo)
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "-q", "--ff-only", f"task/{SPEC}-{TASK}-demo")
    git(repo, "checkout", "-q", "-b", "task/07-03-next")
    write(repo, "backend/src/app/portfolio/other.py", "X = 1\n")
    commit(repo)
    assert check(repo)[0] == 0


# --- dependencies --------------------------------------------------------------------------

PY_BITES = [
    (
        "project dependencies",
        '    "httpx==0.28.1",\n',
        '    "httpx==0.28.1",\n    "requests>=2",\n',
    ),
    (
        "optional dependencies",
        'extra = ["structlog>=25"]',
        'extra = ["structlog>=25", "Rich[jupyter]>=13"]',
    ),
    ("dependency group", 'lint = ["ruff>=0.14"]', 'lint = ["ruff>=0.14", "mypy"]'),
    ("new group", "[tool.uv]", 'typing = ["types-requests"]\n\n[tool.uv]'),
    ("uv dev-dependencies", '"pyright>=1.1"', '"pyright>=1.1", "mypy"'),
]
PY_PASSES = [
    ("version bump", '"httpx==0.28.1"', '"httpx==0.29.0"'),
    (
        "named in the spec",
        '    "httpx==0.28.1",\n',
        '    "httpx==0.28.1",\n    "python_dateutil>=2.9",\n',
    ),
    (
        "named in the PRD, case and separator",
        'lint = ["ruff>=0.14"]',
        'lint = ["ruff>=0.14", "NumPy"]',
    ),
    ("not a dependency table", "line-length = 100", 'line-length = 100\nsrc = ["requests"]'),
    ("uv dev-dependencies bump", '"pyright>=1.1"', '"pyright>=1.2"'),
    (
        "other tool.uv key",
        'dev-dependencies = ["pyright>=1.1"]',
        'dev-dependencies = ["pyright>=1.1"]\nenvironments = ["sys_platform == \'darwin\'"]',
    ),
    (
        "array of tables resets the table",
        "[tool.uv]",
        '[[tool.uv.index]]\nname = "mirror"\nextras = ["requests"]\n\n[tool.uv]',
    ),
    (
        "include-group",
        '    {include-group = "lint"},\n',
        '    {include-group = "lint"},\n    {include-group = "x"},\n',
    ),
]


@pytest.mark.parametrize(("name", "old", "new"), PY_BITES, ids=[n for n, _, _ in PY_BITES])
def test_new_python_dependency_bites(repo: Path, name: str, old: str, new: str) -> None:
    edit_pyproject(repo, old, new)
    commit(repo)
    code, payload = check(repo)
    assert code == 1, name
    assert kinds(payload) == ["dependency"]
    assert payload["hard_stops"][0]["file"] == "backend/pyproject.toml"


@pytest.mark.parametrize(("name", "old", "new"), PY_PASSES, ids=[n for n, _, _ in PY_PASSES])
def test_python_dependency_near_miss_passes(repo: Path, name: str, old: str, new: str) -> None:
    edit_pyproject(repo, old, new)
    commit(repo)
    code, payload = check(repo)
    assert (code, payload["hard_stops"]) == (0, []), name


@pytest.mark.parametrize(
    "section", ["dependencies", "devDependencies", "peerDependencies", "optionalDependencies"]
)
def test_new_npm_dependency_bites(repo: Path, section: str) -> None:
    edit_package(repo, section, "left-pad")
    commit(repo)
    code, payload = check(repo)
    assert code == 1
    assert kinds(payload) == ["dependency"]
    assert "left-pad" in payload["hard_stops"][0]["detail"]


@pytest.mark.parametrize(
    ("name", "section", "package"),
    [
        ("version bump", "dependencies", "react"),
        ("named in the PRD", "dependencies", "@tanstack/react-query"),
        ("named in the spec, case-insensitive", "devDependencies", "sparkline"),
        ("not a dependency map", "scripts", "left-pad"),
    ],
)
def test_npm_dependency_near_miss_passes(repo: Path, name: str, section: str, package: str) -> None:
    edit_package(repo, section, package, "99.0.0")
    commit(repo)
    code, payload = check(repo)
    assert (code, payload["hard_stops"]) == (0, []), name


def test_unscoped_name_does_not_pass_on_a_scoped_mention(repo: Path) -> None:
    edit_package(repo, "dependencies", "react-query")  # the PRD names @tanstack/react-query
    commit(repo)
    assert kinds(check(repo)[1]) == ["dependency"]


def test_name_in_another_spec_or_inside_a_longer_word_still_bites(repo: Path) -> None:
    edit_package(repo, "dependencies", "leftpad")  # only spec 08 names it
    edit_package(repo, "dependencies", "pand")  # a prefix of "pandas" in the PRD
    commit(repo)
    code, payload = check(repo)
    assert code == 1
    assert sorted(s["detail"].split("`")[1] for s in payload["hard_stops"]) == ["leftpad", "pand"]


def test_task_naming_its_dependency_in_the_spec_does_not_whitelist_it(repo: Path) -> None:
    edit_package(repo, "dependencies", "left-pad")
    write(repo, f"docs/specs/{SPEC}-demo.md", SPEC_TEXT + "\nUses left-pad.\n")
    commit(repo)
    assert kinds(check(repo)[1]) == ["dependency"]


# --- hosts ---------------------------------------------------------------------------------


def test_new_allowlist_host_bites(repo: Path) -> None:
    edit_allowlist(repo, "evil.example.org.attacker.net")
    commit(repo)
    code, payload = check(repo)
    assert code == 1
    assert kinds(payload) == ["host"]
    assert payload["hard_stops"][0]["file"] == ".claude/hooks/guard-config.json"


def test_reformatted_allowlist_passes(repo: Path) -> None:
    write(repo, ".claude/hooks/guard-config.json", json.dumps(GUARD_CONFIG) + "\n")
    commit(repo)
    assert check(repo)[0] == 0


HOST_BITES = [
    ("python source", "backend/src/app/marketdata/feed.py", 'URL = "https://api.stooq.com/q"\n'),
    (
        "frontend source",
        "frontend/src/lib/cdn.ts",
        "export const cdn = 'http://cdn.jsdelivr.net/x';\n",
    ),
    ("port and user", "compose.yaml", "url: https://user@data.example-feeds.com:8443/x\n"),
    ("path with a space", "backend/src/app/market data/feed.py", 'U = "https://api.stooq.com/q"\n'),
    ("C-quoted path", 'backend/src/app/we"ird\\name.py', 'U = "https://api.stooq.com/q"\n'),
    ("w3.org outside a namespace", "frontend/src/w3.ts", 'fetch("https://www.w3.org/x");\n'),
    ("subdomain of an allowed host", "backend/src/app/a.py", 'U = "https://www.pypi.org/simple"\n'),
]
HOST_PASSES = [
    (
        "allowlisted",
        "backend/src/app/marketdata/feed.py",
        'U = "https://query1.finance.yahoo.com/v7"\n',
    ),
    ("localhost", "frontend/vite.config.ts", "const api = 'http://localhost:8000';\n"),
    ("loopback", "backend/src/app/a.py", 'U = "http://127.0.0.1:5432/db"\n'),
    ("example domain", "backend/src/app/a.py", 'U = "https://api.example.com/x"\n'),
    ("test tld", "backend/src/app/a.py", 'U = "https://broker.test/x"\n'),
    ("invalid tld", "backend/src/app/a.py", 'U = "https://nowhere.invalid/x"\n'),
    ("docs", "docs/specs/07-data.txt", "See https://api.stooq.com/q.\n"),
    ("markdown", "README.md", "See https://api.stooq.com/q.\n"),
    ("tests", "backend/tests/test_feed.py", 'U = "https://api.stooq.com/q"\n'),
    ("frontend test", "frontend/src/feed.test.ts", "const u = 'https://api.stooq.com/q';\n"),
    (
        "xmlns",
        "frontend/src/icon.svg",
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"/>\n',
    ),
    (
        "$schema",
        "frontend/biome.json",
        '{"$schema": "https://biomejs.dev/schemas/1.9/schema.json"}\n',
    ),
    ("compose service name", "compose.yaml", "API_URL: http://api:8000\n"),
    ("template placeholder", "backend/src/app/a.py", 'U = f"https://{host}/x"\n'),
]


@pytest.mark.parametrize(("name", "path", "text"), HOST_BITES, ids=[n for n, _, _ in HOST_BITES])
def test_new_url_host_in_source_bites(repo: Path, name: str, path: str, text: str) -> None:
    write(repo, path, text)
    commit(repo)
    code, payload = check(repo)
    assert code == 1, name
    assert kinds(payload) == ["host"]
    assert payload["hard_stops"][0]["file"] == path
    assert payload["hard_stops"][0]["line"] == 1


@pytest.mark.parametrize(("name", "path", "text"), HOST_PASSES, ids=[n for n, _, _ in HOST_PASSES])
def test_url_host_near_miss_passes(repo: Path, name: str, path: str, text: str) -> None:
    write(repo, path, text)
    commit(repo)
    code, payload = check(repo)
    assert (code, payload["hard_stops"]) == (0, []), name


def test_uncommitted_changes_are_checked_only_with_since_or_for_the_reviewer(repo: Path) -> None:
    write(repo, "backend/src/app/new_feed.py", 'U = "https://api.stooq.com/q"\n')
    assert check(repo)[0] == 0
    code, payload = check(repo, "implementer", "--since", git(repo, "rev-parse", "HEAD"))
    assert code == 1
    assert kinds(payload) == ["host"]
    assert kinds(check(repo, "reviewer")[1]) == ["host"]


# --- roles ---------------------------------------------------------------------------------

ROLE_CASES = [
    ("implementer", "docs/adr/0099-x.md", "implementer-no-adr-or-manual"),
    ("implementer", "docs/manual/guide.md", "implementer-no-adr-or-manual"),
    ("implementer", "backend/src/app/a.py", None),
    ("implementer", "docs/GLOSSARY.md", None),
    ("doc-writer", "backend/src/app/a.py", "doc-writer-docs-only"),
    ("doc-writer", "docs/specs/07-demo.md", "doc-writer-docs-only"),
    ("doc-writer", "docs/adr/0099-x.md", None),
    ("doc-writer", "docs/manual/guide.md", None),
    ("doc-writer", "docs/GLOSSARY.md", None),
    ("doc-writer", "docs/context-map.md", None),
]


@pytest.mark.parametrize(("role", "path", "rule"), ROLE_CASES)
def test_role_path_rules(repo: Path, role: str, path: str, rule: str | None) -> None:
    write(repo, path, "text\n")
    commit(repo)
    code, payload = check(repo, role, "--since", git(repo, "rev-parse", "main"))
    expected = [] if rule is None else [{"path": path, "rule": rule}]
    assert payload["role_violations"] == expected
    assert code == (0 if rule is None else 1)


def implementer_work(root: Path) -> str:
    """Commit implementer code on the task branch; return the HEAD /build records next."""
    write(root, "backend/src/app/a.py", "X = 1\n")
    commit(root, "implementer work")
    return git(root, "rev-parse", "HEAD")


@pytest.mark.parametrize(
    ("path", "content"),
    [("docs/manual/img.png", b"\x89PNG\r\n\x1a\n\x00\x00binary"), ("docs/manual/empty.md", b"")],
    ids=["binary", "empty"],
)
def test_implementer_adding_a_binary_or_empty_manual_file_is_sent_back(
    repo: Path, path: str, content: bytes
) -> None:
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / path).write_bytes(content)
    commit(repo)
    code, payload = check(repo)
    assert code == 1
    assert payload["role_violations"] == [{"path": path, "rule": "implementer-no-adr-or-manual"}]


def test_reviewer_mode_change_counts_as_a_diff(repo: Path) -> None:
    start = implementer_work(repo)
    (repo / "backend/src/app/a.py").chmod(0o755)
    code, payload = check(repo, "reviewer", "--since", start)
    assert code == 1
    assert payload["role_violations"] == [
        {"path": "backend/src/app/a.py", "rule": "reviewer-no-diff"}
    ]


def test_without_since_the_whole_branch_is_the_diff(repo: Path) -> None:
    implementer_work(repo)
    code, payload = check(repo, "doc-writer")
    assert code == 1
    assert payload["role_violations"] == [
        {"path": "backend/src/app/a.py", "rule": "doc-writer-docs-only"}
    ]
    assert check(repo, "reviewer")[0] == 1


def test_doc_writer_with_since_passes_on_its_own_uncommitted_docs(repo: Path) -> None:
    start = implementer_work(repo)
    write(repo, "docs/manual/guide.md", "text\n")
    write(repo, "docs/GLOSSARY.md", "text\n")
    code, payload = check(repo, "doc-writer", "--since", start)
    assert (code, payload["role_violations"], payload["hard_stops"]) == (0, [], [])


def test_doc_writer_with_since_fails_on_its_own_code_edit(repo: Path) -> None:
    start = implementer_work(repo)
    write(repo, "backend/src/app/a.py", "X = 2\n")
    code, payload = check(repo, "doc-writer", "--since", start)
    assert code == 1
    assert payload["role_violations"] == [
        {"path": "backend/src/app/a.py", "rule": "doc-writer-docs-only"}
    ]


def test_reviewer_with_since_and_a_clean_tree_passes(repo: Path) -> None:
    start = implementer_work(repo)
    code, payload = check(repo, "reviewer", "--since", start)
    assert (code, payload["role_violations"]) == (0, [])


def test_reviewer_with_since_fails_on_an_untracked_file(repo: Path) -> None:
    start = implementer_work(repo)
    write(repo, "notes.txt", "scratch\n")
    code, payload = check(repo, "reviewer", "--since", start)
    assert code == 1
    assert payload["role_violations"] == [{"path": "notes.txt", "rule": "reviewer-no-diff"}]


def test_a_deleted_file_counts_as_a_change(repo: Path) -> None:
    start = implementer_work(repo)
    (repo / "backend/src/app/a.py").unlink()
    code, payload = check(repo, "reviewer", "--since", start)
    assert code == 1
    assert payload["role_violations"] == [
        {"path": "backend/src/app/a.py", "rule": "reviewer-no-diff"}
    ]


@pytest.mark.parametrize("committed", [False, True], ids=["uncommitted", "committed"])
def test_reviewer_with_any_diff_since_its_start_fails(repo: Path, committed: bool) -> None:
    start = implementer_work(repo)
    write(repo, "backend/src/app/a.py", "X = 2\n")
    if committed:
        commit(repo, "reviewer edit")
    code, payload = check(repo, "reviewer", "--since", start)
    assert code == 1
    assert payload["role_violations"] == [
        {"path": "backend/src/app/a.py", "rule": "reviewer-no-diff"}
    ]


def test_implementer_default_covers_the_whole_task_branch(repo: Path) -> None:
    write(repo, "docs/adr/0099-x.md", "text\n")
    commit(repo)
    write(repo, "backend/src/app/a.py", "X = 1\n")
    commit(repo)
    code, payload = check(repo)
    assert code == 1
    assert payload["role_violations"] == [
        {"path": "docs/adr/0099-x.md", "rule": "implementer-no-adr-or-manual"}
    ]


SQUASH_MESSAGE = "feat(portfolio): squashed onto main\n\nMerge-round: squash\n"
ADR, MANUAL = "docs/adr/0099-x.md", "docs/manual/guide.md"


def squash_commit(root: Path, message: str = SQUASH_MESSAGE) -> None:
    """The merge-then-squash repair: code and the doc-writer's docs in one commit."""
    write(root, "backend/src/app/a.py", "X = 1\n")
    write(root, ADR, "text\n")
    write(root, MANUAL, "text\n")
    commit(root, message)


def test_implementer_accepts_docs_of_a_squashed_merge_round_commit(repo: Path) -> None:
    squash_commit(repo)
    code, payload = check(repo)
    assert (code, payload["role_violations"]) == (0, [])
    assert payload["squashed_docs"] == [ADR, MANUAL]


def test_squash_commit_without_the_trailer_is_still_a_violation(repo: Path) -> None:
    squash_commit(repo, "feat(portfolio): squashed onto main\n\nSquashed by hand.\n")
    code, payload = check(repo)
    assert code == 1
    assert [v["path"] for v in payload["role_violations"]] == [ADR, MANUAL]
    assert payload["squashed_docs"] == []


@pytest.mark.parametrize("committed", [True, False], ids=["later-commit", "uncommitted"])
def test_docs_changed_again_after_the_squash_are_still_a_violation(
    repo: Path, committed: bool
) -> None:
    squash_commit(repo)
    write(repo, MANUAL, "implementer edit\n")
    if committed:
        commit(repo, "implementer docs edit")
    code, payload = check(repo, "implementer", "--live")
    assert code == 1
    assert payload["role_violations"] == [{"path": MANUAL, "rule": "implementer-no-adr-or-manual"}]
    assert payload["squashed_docs"] == [ADR]


def test_squash_trailer_never_widens_the_doc_writer_or_reviewer(repo: Path) -> None:
    start = git(repo, "rev-parse", "HEAD")
    squash_commit(repo)
    assert check(repo, "doc-writer")[1]["role_violations"] == [
        {"path": "backend/src/app/a.py", "rule": "doc-writer-docs-only"}
    ]
    code, payload = check(repo, "reviewer", "--since", start)
    assert code == 1
    assert {v["path"] for v in payload["role_violations"]} == {
        ADR, MANUAL, "backend/src/app/a.py"
    }  # fmt: skip


# --- hard-stop files -----------------------------------------------------------------------


def stops_dir(root: Path) -> Path:
    return root / ".backlog" / SPEC / "hard-stops"


def front_matter(path: Path) -> dict[str, str]:
    lines = path.read_text().splitlines()
    assert lines[0] == "---"
    end = lines.index("---", 1)
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        key, _, value = line.partition(": ")
        fields[key] = json.loads(value) if value.startswith('"') else value
    return fields


def test_hard_stop_file_written_once_per_open_stop(repo: Path) -> None:
    edit_package(repo, "dependencies", "left-pad")
    commit(repo)
    code, payload = check(repo)
    assert code == 1
    files = sorted(stops_dir(repo).glob("*.md"))
    assert [f.name for f in files] == [f"{TASK}-1.md"]
    assert payload["hard_stops"][0]["stop"] == str(files[0])
    fields = front_matter(files[0])
    assert (fields["task"], fields["kind"], fields["status"]) == (TASK, "dependency", "open")

    code, payload = check(repo)
    assert code == 1
    assert [f.name for f in sorted(stops_dir(repo).glob("*.md"))] == [f"{TASK}-1.md"]
    assert payload["new_stops"] == []

    edit_allowlist(repo, "files.example-cdn.net")
    commit(repo)
    check(repo)
    assert [f.name for f in sorted(stops_dir(repo).glob("*.md"))] == [
        f"{TASK}-1.md",
        f"{TASK}-2.md",
    ]


def test_answered_identical_stop_is_not_reraised(repo: Path) -> None:
    edit_package(repo, "dependencies", "left-pad")
    commit(repo)
    check(repo)
    code, payload = run(repo, "answer", SPEC, f"{TASK}-1.md", "--answer", "Allowed.")
    assert code == 0, payload
    code, payload = check(repo)
    assert code == 0
    assert payload["hard_stops"] == []
    assert [s["detail"] for s in payload["answered"]] == [
        front_matter(stops_dir(repo) / f"{TASK}-1.md")["detail"]
    ]
    assert len(list(stops_dir(repo).glob("*.md"))) == 1


def test_state_lives_in_the_main_checkout_when_run_from_a_task_worktree(repo: Path) -> None:
    git(repo, "checkout", "-q", "main")
    worktree = repo / ".worktrees" / f"{SPEC}-{TASK}"
    git(repo, "worktree", "add", "-q", "-b", "task/07-02-wt", str(worktree))
    write(worktree, "backend/src/app/a.py", 'U = "https://api.stooq.com/q"\n')
    commit(worktree)
    code, payload = run(worktree, "check", SPEC, TASK, "--role", "implementer")
    assert code == 1
    assert kinds(payload) == ["host"]
    assert len(list(stops_dir(repo).glob("*.md"))) == 1
    assert not (worktree / ".backlog").exists()


def test_raise_open_and_answer(repo: Path) -> None:
    code, payload = run(
        repo, "raise", SPEC, TASK, "--question", "Keep v1 API?", "--options", "keep; drop"
    )
    assert code == 0
    raised = Path(payload["file"])
    assert raised.parent == stops_dir(repo)
    fields = front_matter(raised)
    assert (fields["kind"], fields["status"], fields["question"]) == (
        "agent",
        "open",
        "Keep v1 API?",
    )
    second = Path(run(repo, "raise", SPEC, TASK, "--question", "Another?")[1]["file"])
    assert second.name == f"{TASK}-2.md"

    code, payload = run(repo, "open", SPEC)
    assert code == 0
    assert [Path(s["file"]).name for s in payload["open"]] == [f"{TASK}-1.md", f"{TASK}-2.md"]

    code, payload = run(repo, "answer", SPEC, str(raised), "--answer", "keep")
    assert code == 0
    fields = front_matter(raised)
    assert (fields["status"], fields["answer"]) == ("answered", "keep")
    assert [Path(s["file"]).name for s in run(repo, "open", SPEC)[1]["open"]] == [f"{TASK}-2.md"]

    assert run(repo, "answer", SPEC, raised.name, "--answer", "again")[0] == 1


def test_malformed_stop_file_is_an_input_error(repo: Path) -> None:
    stops_dir(repo).mkdir(parents=True)
    (stops_dir(repo) / f"{TASK}-1.md").write_text('---\ntask: "02\nstatus: open\n---\n')
    code, payload = run(repo, "open", SPEC)
    assert code == 2
    assert "malformed hard-stop file" in payload["error"]


@pytest.mark.parametrize(
    "args",
    [
        ["check", "7", TASK, "--role", "implementer"],
        ["check", SPEC, "2", "--role", "implementer"],
        ["check", SPEC, TASK, "--role", "orchestrator"],
        ["check", "09", TASK, "--role", "implementer", "--worktree", "."],
        ["check", SPEC, TASK, "--role", "implementer"],
        ["check", SPEC, TASK, "--role", "reviewer", "--worktree", ".", "--since", "nope"],
        ["answer", SPEC, "../../state.json", "--answer", "x"],
        ["answer", SPEC, "02-9.md", "--answer", "x"],
        ["frobnicate"],
    ],
    ids=[
        "bad spec",
        "bad task",
        "bad role",
        "no spec file",
        "no worktree",
        "bad since",
        "escape",
        "missing",
        "unknown",
    ],
)
def test_usage_errors_exit_2_with_json(repo: Path, args: list[str]) -> None:
    code, payload = run(repo, *args)
    assert code == 2
    assert "error" in payload


# --- fix-forward 00e-09 --------------------------------------------------------------------


def test_live_flag_adds_uncommitted_changes_for_the_implementer(repo: Path) -> None:
    write(repo, "docs/manual/guide.md", "uncommitted manual\n")
    write(repo, "backend/src/app/feed.py", 'U = "https://api.stooq.com/q"\n')
    assert check(repo)[0] == 0  # committed work only: nothing left behind is seen
    code, payload = check(repo, "implementer", "--live")
    assert code == 1
    assert payload["live"] is True
    assert kinds(payload) == ["host"]
    assert payload["role_violations"] == [
        {"path": "docs/manual/guide.md", "rule": "implementer-no-adr-or-manual"}
    ]


def test_live_flag_with_a_clean_tree_matches_the_committed_diff(repo: Path) -> None:
    implementer_work(repo)
    assert check(repo, "implementer", "--live")[0] == 0


def test_batched_diff_keeps_added_lines_per_file(repo: Path) -> None:
    padding = "\n".join(f"X{i} = {i}" for i in range(5)) + "\n"
    write(repo, "backend/src/app/one.py", padding + 'A = "https://one.stooq.com/q"\n')
    write(repo, "backend/src/app/two dir/two.py", 'B = "https://two.stooq.com/q"\n' + padding)
    write(repo, "backend/src/app/three.py", padding + padding + 'C = "https://three.stooq.com"\n')
    write(repo, "docs/manual/img.png", "\x00binary")  # a file with no hunks between them
    commit(repo)
    code, payload = check(repo)
    assert code == 1
    found = {(s["file"], s["line"]) for s in payload["hard_stops"]}
    assert found == {
        ("backend/src/app/one.py", 6),
        ("backend/src/app/two dir/two.py", 1),
        ("backend/src/app/three.py", 11),
    }


def mention_on_main(root: Path, text: str) -> None:
    git(root, "checkout", "-q", "main")
    write(root, "docs/prd/4-technology-stack-prd.md", PRD_TEXT + text)
    commit(root, "prd")
    git(root, "checkout", "-q", f"task/{SPEC}-{TASK}-demo")


def test_slash_joined_names_in_the_spec_clear_every_name(repo: Path) -> None:
    mention_on_main(repo, "Charts use scipy/statsmodels.\n")
    edit_package(repo, "dependencies", "scipy")
    edit_package(repo, "dependencies", "statsmodels")
    commit(repo)
    assert check(repo)[1]["hard_stops"] == []


def test_scope_does_not_clear_the_bare_name_even_next_to_a_slash_list(repo: Path) -> None:
    mention_on_main(repo, "Use scipy/statsmodels and @acme/widgets.\n")
    edit_package(repo, "dependencies", "widgets")
    commit(repo)
    assert kinds(check(repo)[1]) == ["dependency"]
