"""Guards that prove the lint and secret gates bite (spec 00b, W25).

Each test plants a violation in a temp directory and expects the tool to refuse it.
"""

import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

# A function with cyclomatic complexity 11 (one base path + ten branches), over the limit of 10.
OVER_COMPLEX = (
    "def f(x: int) -> int:\n"
    + "".join(f"    if x == {n}:\n        return {n}\n" for n in range(10))
    + "    return -1\n"
)

BACKEND = Path(__file__).resolve().parents[2]


def _ruff(*args: str, cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        [sys.executable, "-m", "ruff", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def test_over_complex_function_fails_ruff_c90(tmp_path: Path) -> None:
    (tmp_path / "planted.py").write_text(OVER_COMPLEX)
    # Use the project's config (max-complexity 10) so the guard tracks the real setting.
    result = _ruff(
        "check",
        "--config",
        str(BACKEND / "pyproject.toml"),
        "--select",
        "C90",
        str(tmp_path / "planted.py"),
        cwd=tmp_path,
    )
    assert result.returncode != 0
    assert "C901" in result.stdout


def test_simple_function_passes_ruff_c90(tmp_path: Path) -> None:
    (tmp_path / "ok.py").write_text("def f(x: int) -> int:\n    return x\n")
    result = _ruff(
        "check",
        "--config",
        str(BACKEND / "pyproject.toml"),
        "--select",
        "C90",
        str(tmp_path / "ok.py"),
        cwd=tmp_path,
    )
    assert result.returncode == 0


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks binary not installed")
def test_planted_secret_is_detected_by_gitleaks(tmp_path: Path) -> None:
    # Built at runtime so the repo itself never contains a literal key that scanners flag.
    fake_key = "AKIA" + "QYLPMST7XKRNZB3D"
    (tmp_path / "config.py").write_text(f'AWS_ACCESS_KEY_ID = "{fake_key}"\n')
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["gitleaks", "dir", str(tmp_path), "--no-banner", "--exit-code", "7"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 7, result.stdout + result.stderr


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks binary not installed")
def test_clean_directory_passes_gitleaks(tmp_path: Path) -> None:
    (tmp_path / "config.py").write_text('GREETING = "hello"\n')
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["gitleaks", "dir", str(tmp_path), "--no-banner", "--exit-code", "7"],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def _hook_command() -> list[str]:
    """The gitleaks entry of the pre-commit hook, read from the config so the test cannot drift."""
    config = yaml.safe_load((BACKEND.parent / ".pre-commit-config.yaml").read_text())
    for repo in config["repos"]:
        for hook in repo["hooks"]:
            if hook["id"] == "gitleaks":
                return shlex.split(hook["entry"])
    raise AssertionError("no gitleaks hook in .pre-commit-config.yaml")


def _staged_hook_run(tmp_path: Path, content: str) -> subprocess.CompletedProcess[str]:
    def git(*args: str) -> None:
        subprocess.run(  # noqa: S603 (fixed argv, no shell)
            ["git", "-C", str(tmp_path), *args],  # noqa: S607
            capture_output=True,
            check=True,
        )

    git("init", "-q")
    (tmp_path / "config.py").write_text(content)
    git("add", "config.py")
    return subprocess.run(  # noqa: S603 (argv from the committed hook config)
        _hook_command(), cwd=tmp_path, capture_output=True, text=True, check=False
    )


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks binary not installed")
def test_precommit_hook_command_blocks_staged_secret(tmp_path: Path) -> None:
    fake_key = "AKIA" + "QYLPMST7XKRNZB3D"  # built at runtime, never a literal in the repo
    result = _staged_hook_run(tmp_path, f'AWS_ACCESS_KEY_ID = "{fake_key}"\n')
    assert result.returncode != 0, result.stdout + result.stderr


@pytest.mark.skipif(shutil.which("gitleaks") is None, reason="gitleaks binary not installed")
def test_precommit_hook_command_passes_clean_staged_file(tmp_path: Path) -> None:
    result = _staged_hook_run(tmp_path, 'GREETING = "hello"\n')
    assert result.returncode == 0, result.stdout + result.stderr
