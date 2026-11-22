"""Guards that prove the lint and secret gates bite (spec 00b, W25).

Each test plants a violation in a temp directory and expects the tool to refuse it.
"""

import ast
import os
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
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


# ------------------------------------------------- real hooks, real commit (W24, S4)


def _git(
    cwd: Path, *args: str, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(cwd), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
        env=env,
        timeout=120,
    )


@pytest.mark.skipif(
    shutil.which("gitleaks") is None or shutil.which("pre-commit") is None,
    reason="gitleaks or pre-commit not installed",
)
@pytest.mark.parametrize("where", ["main-checkout", "linked-worktree"])
def test_installed_hooks_block_a_secret_commit(tmp_path: Path, where: str) -> None:
    """Install the committed hook config with pre-commit (offline local hooks only) and prove
    `git commit` of a secret fails, in the checkout and in a linked worktree."""
    repo = (tmp_path / "repo").resolve()
    repo.mkdir()
    for args in (
        ("init", "-q", "-b", "main"),
        ("config", "user.email", "t@example.com"),
        ("config", "user.name", "t"),
        ("config", "commit.gpgsign", "false"),
    ):
        assert _git(repo, *args).returncode == 0
    config = yaml.safe_load((BACKEND.parent / ".pre-commit-config.yaml").read_text())
    local = next(r for r in config["repos"] if r["repo"] == "local")
    local["hooks"] = [h for h in local["hooks"] if h["id"] == "gitleaks"]
    config["repos"] = [local]
    (repo / ".pre-commit-config.yaml").write_text(yaml.safe_dump(config))
    _git(repo, "add", ".")
    assert _git(repo, "commit", "-q", "-m", "tooling").returncode == 0
    env = {**os.environ, "PRE_COMMIT_HOME": str(tmp_path / "pc-home")}
    subprocess.run(
        ["pre-commit", "install", "--config", ".pre-commit-config.yaml"],  # noqa: S607
        cwd=repo,
        env=env,
        check=True,
        capture_output=True,
        timeout=120,
    )
    target = repo
    if where == "linked-worktree":
        target = (tmp_path / "wt").resolve()
        assert (
            _git(repo, "worktree", "add", "-q", "-b", "task/01-01-x", str(target)).returncode == 0
        )
    head = _git(target, "rev-parse", "HEAD").stdout
    fake_key = "AKIA" + "QYLPMST7XKRNZB3D"  # built at runtime, never a literal in the repo
    (target / "config.py").write_text(f'AWS_ACCESS_KEY_ID = "{fake_key}"\n')
    _git(target, "add", "config.py")
    blocked = _git(target, "commit", "-m", "feat: leak", env=env)
    assert blocked.returncode != 0, blocked.stdout + blocked.stderr
    assert "gitleaks" in blocked.stdout + blocked.stderr
    assert _git(target, "rev-parse", "HEAD").stdout == head
    (target / "config.py").write_text('GREETING = "hello"\n')
    _git(target, "add", "config.py")
    clean = _git(target, "commit", "-m", "feat: clean", env=env)
    assert clean.returncode == 0, clean.stdout + clean.stderr


# ------------------------------------------ guard code is linted and typed like the backend

REPO_ROOT = BACKEND.parent
GUARD_DIRS = (".claude/hooks", "scripts")


def _guard_python_files() -> list[Path]:
    return sorted(p for d in GUARD_DIRS for p in (REPO_ROOT / d).glob("*.py"))


def test_ruff_pre_commit_hooks_cover_guard_code() -> None:
    config = yaml.safe_load((REPO_ROOT / ".pre-commit-config.yaml").read_text())
    ruff = next(r for r in config["repos"] if "ruff" in r["repo"])
    for hook in ruff["hooks"]:
        for path in (
            ".claude/hooks/guard.py",
            "scripts/queue_ticket.py",
            "backend/src/app/main.py",
        ):
            assert re.search(hook["files"], path), (hook["id"], path)


@pytest.mark.parametrize("target", ["lint", "check.sh"])
def test_make_lint_and_check_cover_guard_code(target: str) -> None:
    text = (REPO_ROOT / ("Makefile" if target == "lint" else "scripts/check.sh")).read_text()
    for flag in ("ruff check", "ruff format --check"):
        lines = [line for line in text.splitlines() if flag in line]
        assert lines and all("../.claude/hooks" in ln and "../scripts" in ln for ln in lines), flag


def test_guard_dirs_lint_as_python_39_with_the_backend_rules() -> None:
    for directory in GUARD_DIRS:
        config = tomllib.loads((REPO_ROOT / directory / "ruff.toml").read_text())
        assert config["target-version"] == "py39"
        extended = (REPO_ROOT / directory / config["extend"]).resolve()
        assert extended == BACKEND / "pyproject.toml"


def test_pyright_strict_covers_guard_code_as_python_39() -> None:
    pyright = tomllib.loads((BACKEND / "pyproject.toml").read_text())["tool"]["pyright"]
    assert pyright["typeCheckingMode"] == "strict"
    envs = {e["root"]: e.get("pythonVersion") for e in pyright["executionEnvironments"]}
    for directory in GUARD_DIRS:
        assert "../" + directory in pyright["include"]
        assert envs["../" + directory] == "3.9"


@pytest.mark.parametrize("path", _guard_python_files(), ids=lambda p: p.name)
def test_guard_code_parses_as_python_39(path: Path) -> None:
    """Hooks run under the system python3 (3.9+), never uv's interpreter."""
    ast.parse(path.read_text(), filename=str(path), feature_version=(3, 9))
