"""The single PreToolUse entry point, .claude/hooks/guard.py (spec 00c, W22).

One Python process per tool call runs every guard that applies to the tool. These tests run it
the way Claude Code does (JSON on stdin, decision on stdout) and prove three things: each guard
still bites through it, it fails closed on an internal error or a slow git, and the common calls
spawn no git subprocess at all (hooks stay light).
"""

import json
import os
import shutil
import stat
import subprocess
import time
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
HOOKS = REPO / ".claude" / "hooks"
REAL_GIT = shutil.which("git") or "/usr/bin/git"


class Checkout:
    """A git repo on a task branch, a fake HOME and a folder outside both."""

    def __init__(self, base: Path) -> None:
        self.root = (base / "repo").resolve()
        self.root.mkdir()
        self.home = (base / "home").resolve()
        self.home.mkdir()
        self.outside = (base / "outside").resolve()
        self.outside.mkdir()
        run = [REAL_GIT, "-C", str(self.root)]
        subprocess.run([*run, "init", "-q", "-b", "task"], check=True)  # noqa: S603
        (self.root / "README.md").write_text("hi\n")
        subprocess.run([*run, "add", "README.md"], check=True)  # noqa: S603
        ident = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run([*run, *ident, "commit", "-qm", "init"], check=True)  # noqa: S603


@pytest.fixture
def checkout(tmp_path: Path) -> Checkout:
    return Checkout(tmp_path)


@pytest.fixture
def hooks(tmp_path: Path) -> Path:
    """A copy of the hooks whose config allows no scratchpad roots: inside the sandbox every temp
    folder is under the scratchpad the write guard allows, so `outside` would be writable."""
    copy = tmp_path / "hooks-no-scratchpad"
    shutil.copytree(HOOKS, copy, ignore=shutil.ignore_patterns("__pycache__"))
    config = json.loads((copy / "guard-config.json").read_text())
    config["write_guard"]["extra_write_roots"] = []
    (copy / "guard-config.json").write_text(json.dumps(config))
    return copy


def shim_git(tmp_path: Path, body: str) -> dict[str, str]:
    """PATH with a `git` shim first; returns the env to run the hook with."""
    bin_dir = tmp_path / "shim-bin"
    bin_dir.mkdir()
    shim = bin_dir / "git"
    shim.write_text("#!/bin/sh\n" + body)
    shim.chmod(shim.stat().st_mode | stat.S_IXUSR)
    return {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}


def run_guard(
    checkout: Checkout,
    tool: str,
    tool_input: dict[str, Any],
    extra_env: dict[str, str] | None = None,
    script: Path = HOOKS / "guard.py",
) -> tuple[bool, str]:
    payload = {
        "cwd": str(checkout.root),
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": tool_input,
    }
    return run_raw(checkout, json.dumps(payload), extra_env, script)


def run_raw(
    checkout: Checkout,
    stdin: str,
    extra_env: dict[str, str] | None = None,
    script: Path = HOOKS / "guard.py",
) -> tuple[bool, str]:
    proc = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["python3", str(script)],  # noqa: S607
        input=stdin,
        capture_output=True,
        text=True,
        env={**os.environ, "HOME": str(checkout.home), **(extra_env or {})},
        check=False,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    if not proc.stdout.strip():
        return False, ""
    out = json.loads(proc.stdout)["hookSpecificOutput"]
    assert out["permissionDecision"] == "deny"
    return True, out["permissionDecisionReason"]


@pytest.mark.parametrize(
    ("tool", "tool_input", "guard"),
    [
        ("Bash", {"command": "git push origin task"}, "git-guard"),
        ("Bash", {"command": "cat .env"}, "secret-read-guard"),
        ("Bash", {"command": "touch {outside}/x"}, "write-guard"),
        ("Write", {"file_path": "{outside}/x"}, "write-guard"),
        ("Read", {"file_path": "{root}/.env"}, "secret-read-guard"),
        ("Glob", {"pattern": "**/.env*"}, "secret-read-guard"),
    ],
)
def test_each_guard_bites_through_the_dispatcher(
    checkout: Checkout, hooks: Path, tool: str, tool_input: dict[str, str], guard: str
) -> None:
    filled = {
        k: v.replace("{outside}", str(checkout.outside)).replace("{root}", str(checkout.root))
        for k, v in tool_input.items()
    }
    denied, reason = run_guard(checkout, tool, filled, script=hooks / "guard.py")
    assert denied and reason.startswith(guard + ":"), reason


@pytest.mark.parametrize(
    ("tool", "tool_input"),
    [
        ("Bash", {"command": "git status && make check"}),
        ("Bash", {"command": "echo hi > out.txt"}),
        ("Write", {"file_path": "{root}/src/x.py"}),
        ("Read", {"file_path": "{root}/README.md"}),
        ("Grep", {"pattern": "def main"}),
        ("WebFetch", {"url": "https://example.com"}),
    ],
)
def test_normal_calls_pass_through_the_dispatcher(
    checkout: Checkout, tool: str, tool_input: dict[str, str]
) -> None:
    filled = {k: v.replace("{root}", str(checkout.root)) for k, v in tool_input.items()}
    assert run_guard(checkout, tool, filled) == (False, "")


def test_fails_closed_on_malformed_input(checkout: Checkout) -> None:
    for stdin in ("not json", "", "[]", "null", '{"tool_name": "Bash", "tool_input": {}}'):
        denied, reason = run_raw(checkout, stdin)
        assert denied and "failed closed" in reason, stdin


def test_fails_closed_on_an_internal_exception(checkout: Checkout, tmp_path: Path) -> None:
    broken = tmp_path / "hooks"
    shutil.copytree(HOOKS, broken, ignore=shutil.ignore_patterns("__pycache__"))
    (broken / "guard-config.json").write_text("{")
    for tool, tool_input in (
        ("Bash", {"command": "ls"}),
        ("Write", {"file_path": str(checkout.root / "a")}),
        ("Read", {"file_path": str(checkout.root / "a")}),
    ):
        denied, reason = run_guard(checkout, tool, tool_input, script=broken / "guard.py")
        assert denied and "failed closed" in reason, tool


def test_fails_closed_when_git_hangs(checkout: Checkout, tmp_path: Path) -> None:
    env = shim_git(tmp_path, "sleep 30\n")
    start = time.monotonic()
    denied, reason = run_guard(checkout, "Bash", {"command": "git commit -m x"}, env)
    elapsed = time.monotonic() - start
    assert denied and "failed closed" in reason and "TimeoutExpired" in reason, reason
    assert elapsed < 8, f"git timeout must stay well under the 10 s hook timeout ({elapsed:.1f}s)"


@pytest.mark.parametrize(
    ("tool", "tool_input", "max_git_calls"),
    [
        ("Bash", {"command": "ls -la"}, 0),
        ("Bash", {"command": "echo hi > out.txt && cat README.md"}, 0),
        ("Bash", {"command": "git status && git diff && git add README.md"}, 0),
        ("Write", {"file_path": "{root}/src/x.py"}, 0),
        ("Read", {"file_path": "{root}/README.md"}, 0),
        ("Bash", {"command": "git commit -m x && git commit --amend --no-edit"}, 1),
    ],
)
def test_common_calls_spawn_few_git_processes(
    checkout: Checkout, tmp_path: Path, tool: str, tool_input: dict[str, str], max_git_calls: int
) -> None:
    log = tmp_path / "git-calls.log"
    env = shim_git(tmp_path, f'echo "$@" >> "{log}"\nexec "{REAL_GIT}" "$@"\n')
    filled = {k: v.replace("{root}", str(checkout.root)) for k, v in tool_input.items()}
    assert run_guard(checkout, tool, filled, env) == (False, "")
    calls = log.read_text().splitlines() if log.exists() else []
    assert len(calls) <= max_git_calls, calls
