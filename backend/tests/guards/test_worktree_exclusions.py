"""Task worktrees under `.worktrees/` (spec 00d) are invisible to the tree-scanning checks.

Each test plants an offending file under `.worktrees/` and the same file outside it, so it
proves both that the check bites and that the worktree copy is skipped.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

from tests.guards.fake_identifiers import scan_tree

REPO = Path(__file__).resolve().parents[3]
PLANTED = ".worktrees/00d-01/backend/tests/fixtures/customer.json"
CONTROL = "backend/tests/fixtures/customer.json"


def plant(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.mark.parametrize("globs", [None, ("**/*",)])
def test_fake_identifier_scan_skips_worktrees(
    tmp_path: Path, globs: tuple[str, ...] | None
) -> None:
    text = '{"email": "real.person@gmail.com"}\n'
    plant(tmp_path, PLANTED, text)
    plant(tmp_path, CONTROL, text)
    findings = (
        scan_tree(tmp_path, allow=set())
        if globs is None
        else scan_tree(tmp_path, allow=set(), globs=globs)
    )
    assert [f.path.as_posix() for f in findings] == [CONTROL]


def ruff(cwd: Path) -> subprocess.CompletedProcess[str]:
    exe = shutil.which("ruff")
    assert exe is not None
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        [exe, "check", "--no-cache", "."],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def test_ruff_skips_worktrees(tmp_path: Path) -> None:
    shutil.copy(REPO / "backend" / "pyproject.toml", tmp_path / "pyproject.toml")
    plant(tmp_path, ".worktrees/00d-01/bad.py", "import os\n")
    assert ruff(tmp_path).returncode == 0
    plant(tmp_path, "bad.py", "import os\n")
    result = ruff(tmp_path)
    assert result.returncode != 0
    assert ".worktrees" not in result.stdout


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks not on PATH")
def test_gitleaks_config_skips_worktrees(tmp_path: Path) -> None:
    shutil.copy(REPO / ".gitleaks.toml", tmp_path / ".gitleaks.toml")
    token = "ghp_" + "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3z5A"  # split: no literal for gitleaks
    plant(tmp_path, ".worktrees/00d-01/creds.txt", f'token = "{token}"\n')
    report = tmp_path / "report.json"

    def scan() -> int:
        return subprocess.run(  # noqa: S603 (fixed argv, no shell)
            [  # noqa: S607
                "gitleaks",
                "dir",
                "--no-banner",
                "--report-format",
                "json",
                "--report-path",
                str(report),
                ".",
            ],
            cwd=tmp_path,
            capture_output=True,
            check=False,
            timeout=60,
        ).returncode

    assert scan() == 0
    plant(tmp_path, "creds.txt", f'token = "{token}"\n')
    assert scan() != 0
    assert ".worktrees" not in report.read_text()


@pytest.mark.parametrize(
    ("config", "entry"),
    [
        ("backend/pyproject.toml", '"../.worktrees"'),  # pyright exclude
        ("frontend/eslint.config.js", '"**/.worktrees"'),  # ESLint ignores
        ("frontend/vite.config.ts", '"**/.worktrees/**"'),  # Vitest exclude
        ("frontend/.prettierignore", ".worktrees"),  # Prettier
    ],
)
def test_each_tool_config_lists_the_worktree_exclusion(config: str, entry: str) -> None:
    """Config-level check for the tools too slow to run here (pyright, Vitest, ESLint,
    Prettier): each one's config names `.worktrees`."""
    lines = [line.strip().rstrip(",") for line in (REPO / config).read_text().splitlines()]
    assert any(entry in line for line in lines), f"{config} does not exclude {entry}"
