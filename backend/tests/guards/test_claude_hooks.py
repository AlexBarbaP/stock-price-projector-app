"""Table-driven tests for the Claude Code PreToolUse guards in .claude/hooks/.

Each hook is run as Claude Code runs it: a JSON payload on stdin, decision read from
stdout. The deny lists come from the same guard-config.json the hooks read, so the
tests cannot drift from the rules (W25: every rule bites).
"""

import fnmatch
import json
import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
HOOKS = REPO / ".claude" / "hooks"
CONFIG: dict[str, Any] = json.loads((HOOKS / "guard-config.json").read_text())
SECRET_CFG: dict[str, Any] = CONFIG["secret_read_guard"]


class Env:
    """A throwaway worktree (`root`), a fake HOME and a folder outside both.

    `far`, when given, holds the real `home` and `outside` folders; `base/home` and
    `base/outside` are symlinks to them, so `root/../outside` still escapes the worktree.
    """

    def __init__(self, base: Path, far: Path | None = None) -> None:
        self.root = (base / "repo").resolve()
        self.root.mkdir()
        for name in ("home", "outside"):
            if far is None:
                (base / name).mkdir()
            else:
                (far / name).mkdir()
                (base / name).symlink_to(far / name)
        self.home = (base / "home").resolve()
        self.outside = (base / "outside").resolve()
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)  # noqa: S603, S607
        (self.root / "link").symlink_to(self.outside)


# Inside the Claude Code sandbox, TMPDIR (so pytest's tmp_path) is /tmp/claude-<uid>, which
# the write guard allows as the session scratchpad: an "outside" folder there could not be
# denied. Then `home` and `outside` live in this repo-local, git-ignored folder instead (the
# sandbox lets tests write there, but not create a git repository there, so `root` stays put).
LOCAL_TMP = REPO / "backend" / ".guard-tmp"


def in_scratch_root(path: Path) -> bool:
    full = str(path.resolve())
    tmp = os.environ.get("TMPDIR", "/tmp").rstrip("/")  # noqa: S108
    for raw in CONFIG["write_guard"]["extra_write_roots"]:
        pat = raw.replace("$TMPDIR", tmp)
        pat = os.path.realpath(os.path.dirname(pat)) + "/" + os.path.basename(pat)
        if fnmatch.fnmatch(full, pat) or fnmatch.fnmatch(full, pat + "/*"):
            return True
    return False


@pytest.fixture
def env(tmp_path: Path) -> Iterator[Env]:
    if not in_scratch_root(tmp_path):
        yield Env(tmp_path)
        return
    LOCAL_TMP.mkdir(exist_ok=True)
    far = Path(tempfile.mkdtemp(dir=LOCAL_TMP))
    try:
        yield Env(tmp_path, far)
    finally:
        shutil.rmtree(far, ignore_errors=True)


def run_hook(
    script: str, env: Env, tool: str, tool_input: dict[str, Any], cwd: Path | None = None
) -> tuple[bool, str]:
    payload = {
        "session_id": "s1",
        "cwd": str(cwd or env.root),
        "permission_mode": "default",
        "hook_event_name": "PreToolUse",
        "tool_name": tool,
        "tool_input": tool_input,
        "tool_use_id": "toolu_1",
    }
    return run_raw(script, env, json.dumps(payload))


def without_scratchpad(base: Path) -> Path:
    """A copy of the hooks whose config allows no scratchpad roots.

    Inside the sandbox every temp folder (so every throwaway git repo) is under the scratchpad
    the write guard allows; this copy tests the worktree rule on its own there.
    """
    hooks = base / "hooks-no-scratchpad"
    shutil.copytree(HOOKS, hooks, ignore=shutil.ignore_patterns("__pycache__"))
    config = json.loads((hooks / "guard-config.json").read_text())
    config["write_guard"]["extra_write_roots"] = []
    (hooks / "guard-config.json").write_text(json.dumps(config))
    return hooks


def run_raw(script: str, env: Env, stdin: str, hooks: Path = HOOKS) -> tuple[bool, str]:
    proc = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["python3", str(hooks / script)],  # noqa: S607
        input=stdin,
        capture_output=True,
        text=True,
        env={**os.environ, "HOME": str(env.home)},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    if not proc.stdout.strip():
        return False, ""
    out = json.loads(proc.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse"
    assert out["permissionDecision"] == "deny"
    return True, out["permissionDecisionReason"]


# ---------------------------------------------------------------- write guard


def write_case(env: Env, tool: str, path: str) -> tuple[bool, str]:
    key = "notebook_path" if tool == "NotebookEdit" else "file_path"
    return run_hook("write_guard.py", env, tool, {key: path})


@pytest.mark.parametrize("tool", CONFIG["write_guard"]["tools"])
def test_write_tools_inside_root_allowed_outside_denied(env: Env, tool: str) -> None:
    assert write_case(env, tool, str(env.root / "a" / "b.py")) == (False, "")
    denied, reason = write_case(env, tool, str(env.outside / "x.py"))
    assert denied and "outside the worktree" in reason


def test_write_dotdot_escape_denied(env: Env) -> None:
    assert write_case(env, "Write", str(env.root / ".." / "outside" / "x"))[0]


def test_write_through_symlink_denied(env: Env) -> None:
    assert write_case(env, "Write", str(env.root / "link" / "x"))[0]


def test_write_from_subdir_cwd_uses_git_top_level(env: Env) -> None:
    sub = env.root / "sub"
    sub.mkdir()
    ok = run_hook("write_guard.py", env, "Write", {"file_path": str(env.root / "top.txt")}, cwd=sub)
    assert ok == (False, "")


def test_write_scratchpad_allowed(env: Env) -> None:
    pad = "/private/tmp/claude-501/proj/session/scratchpad/notes.txt"
    assert write_case(env, "Write", pad) == (False, "")
    tmp_pad = "/tmp/claude-501/x/notes.txt"  # noqa: S108
    assert write_case(env, "Write", tmp_pad) == (False, "")
    assert write_case(env, "Write", "/private/tmp/other/notes.txt")[0]


def test_write_home_denied(env: Env) -> None:
    assert write_case(env, "Edit", str(env.home / ".zshrc"))[0]


BASH_DENIED = [
    "echo hi > {out}/f",
    "echo hi >> {out}/f",
    "echo hi 2> {out}/f",
    "echo hi | tee {out}/f",
    "cp a.txt {out}/f",
    "cp -t {out} a.txt",
    "mv a.txt {out}/f",
    "rm -rf {out}/f",
    "touch {out}/f",
    "mkdir -p {out}/d",
    "sed -i 's/a/b/' {out}/f",
    "sed -i.bak 's/a/b/' {out}/f",
    "ln -s a.txt {out}/f",
    "echo hi > ~/.zshrc",
    "echo hi > $HOME/x",
    "echo hi > {root}/link/f",
    "git status && echo hi > {out}/f",
    "echo hi > $UNKNOWN/x",
    "sed --in-place 's/a/b/' {out}/f",
    "sed --in-place=.orig 's/a/b/' {out}/f",
    "sed -Ei.bak 's/a/b/' {out}/f",
    "cd {out} && touch f",
    "cd {out}; echo hi > f",
    "cd {out}/.. && touch f",
    "pushd {out} && rm f",
    "cd $SOMEWHERE && touch f",
    "echo $(touch {out}/f)",
    "timeout 5 touch {out}/f",
]
BASH_ALLOWED = [
    "ls -la",
    "echo hi > {root}/a.txt",
    "echo hi > out.txt",
    "make check 2>&1 | tail -5",
    "echo hi > /dev/null 2>&1",
    "cp a.txt {root}/b.txt",
    "cp {out}/a.txt .",
    "sed -n '1,5p' {out}/f",
    "rm -rf build",
    "mkdir -p /private/tmp/claude-501/p/s/d",
    "uv run pytest -k 'a > b'",
    "cd backend && touch x",
    "cd {out} && cat f",
    "cd {out} && touch {root}/x",
    "cd {root}/sub && touch x",
    "git commit -F - <<'EOF'\nfeat: x > {out}/f\nEOF",
    "echo hi 2>&1 > out.txt",
    "cat scripts/merge-ff.sh > /dev/null",
]


@pytest.mark.parametrize("cmd", BASH_DENIED)
def test_bash_write_denied(env: Env, cmd: str) -> None:
    cmd = cmd.replace("{out}", str(env.outside)).replace("{root}", str(env.root))
    assert run_hook("write_guard.py", env, "Bash", {"command": cmd})[0], cmd


@pytest.mark.parametrize("cmd", BASH_ALLOWED)
def test_bash_write_allowed(env: Env, cmd: str) -> None:
    cmd = cmd.replace("{out}", str(env.outside)).replace("{root}", str(env.root))
    assert run_hook("write_guard.py", env, "Bash", {"command": cmd}) == (False, ""), cmd


class Worktrees:
    """A main checkout with two sibling linked worktrees and one nested inside the checkout."""

    def __init__(self, base: Path) -> None:
        self.main = (base / "main").resolve()
        self.main.mkdir(parents=True)
        run = ["git", "-C", str(self.main)]
        subprocess.run([*run, "init", "-q", "-b", "main"], check=True)  # noqa: S603
        (self.main / "README.md").write_text("hi\n")
        subprocess.run([*run, "add", "README.md"], check=True)  # noqa: S603
        ident = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run([*run, *ident, "commit", "-qm", "init"], check=True)  # noqa: S603
        self.sibling_a = (base / "wt-a").resolve()
        self.sibling_b = (base / "wt-b").resolve()
        self.nested = self.main / ".worktrees" / "c"
        for path, branch in ((self.sibling_a, "a"), (self.sibling_b, "b"), (self.nested, "c")):
            subprocess.run(  # noqa: S603
                [*run, "worktree", "add", "-q", "-b", branch, str(path)], check=True
            )


def subagent_write(env: Env, cwd: Path, target: Path, hooks: Path) -> tuple[bool, str]:
    payload = {
        "cwd": str(cwd),
        "hook_event_name": "PreToolUse",
        "tool_name": "Write",
        "tool_input": {"file_path": str(target)},
        "agent_id": "agent-1",
    }
    return run_raw("write_guard.py", env, json.dumps(payload), hooks)


def test_subagent_in_linked_worktree_writes_only_its_worktree(env: Env, tmp_path: Path) -> None:
    """W21 for 00d: an implementer in its own worktree cannot touch the checkout or a sibling."""
    trees = Worktrees(tmp_path / "trees")
    hooks = without_scratchpad(tmp_path)
    cases = (
        (trees.sibling_a, (trees.main, trees.sibling_b, trees.nested)),
        (trees.nested, (trees.main, trees.sibling_a)),
    )
    for own, others in cases:
        assert subagent_write(env, own, own / "src" / "x.py", hooks) == (False, ""), own
        for other in others:
            denied, reason = subagent_write(env, own, other / "README.md", hooks)
            assert denied and "outside the worktree" in reason, (own, other)


def test_write_guard_ignores_other_tools(env: Env) -> None:
    assert run_hook("write_guard.py", env, "Read", {"file_path": str(env.outside / "x")}) == (
        False,
        "",
    )


# ------------------------------------------------------------ secret-read guard


def secret(env: Env, tool: str, tool_input: dict[str, Any]) -> tuple[bool, str]:
    return run_hook("secret_read_guard.py", env, tool, tool_input)


def home_paths(env: Env) -> list[str]:
    return [str(env.home) + p[1:] for p in SECRET_CFG["denied_home_paths"]]


def test_read_denied_home_paths(env: Env) -> None:
    for p in home_paths(env):
        denied, reason = secret(
            env,
            "Read",
            {
                "file_path": p
                + ("" if p.endswith(("config.json", "netrc", "credentials")) else "/id")
            },
        )
        assert denied and "credential store" in reason, p


def test_read_denied_via_symlink_into_secret_dir(env: Env) -> None:
    (env.home / ".ssh").mkdir()
    (env.root / "sneaky").symlink_to(env.home / ".ssh")
    assert secret(env, "Read", {"file_path": str(env.root / "sneaky" / "id_rsa")})[0]


@pytest.mark.parametrize("name", [".env", ".env.local", ".env.production"])
def test_read_env_files_denied(env: Env, name: str) -> None:
    assert secret(env, "Read", {"file_path": str(env.root / name)})[0]
    assert secret(env, "Read", {"file_path": str(env.root / "backend" / name)})[0]


def test_read_env_example_allowed(env: Env) -> None:
    assert secret(env, "Read", {"file_path": str(env.root / ".env.example")}) == (False, "")


@pytest.mark.parametrize("sub", ["private/exports/degiro.csv", "private/notes.txt"])
def test_read_private_denied(env: Env, sub: str) -> None:
    assert secret(env, "Read", {"file_path": str(env.root / sub)})[0]


def test_read_normal_files_allowed(env: Env) -> None:
    for p in (
        env.root / "README.md",
        env.root / "backend" / "private_helpers.py",
        env.home / ".zshrc",
    ):
        assert secret(env, "Read", {"file_path": str(p)}) == (False, ""), p


def test_grep_and_glob_paths_and_patterns(env: Env) -> None:
    assert secret(env, "Grep", {"pattern": "KEY", "path": str(env.home / ".aws")})[0]
    assert secret(env, "Grep", {"pattern": "KEY", "path": str(env.root / "private")})[0]
    assert secret(env, "Grep", {"pattern": "KEY", "glob": ".env*"})[0]
    assert secret(env, "Glob", {"pattern": "**/.env*"})[0]
    assert secret(env, "Glob", {"pattern": "*", "path": str(env.root / "private" / "exports")})[0]
    assert secret(env, "Grep", {"pattern": "def main"}) == (False, "")  # default cwd
    assert secret(env, "Grep", {"pattern": "x", "path": str(env.root / "src")}) == (False, "")
    assert secret(env, "Glob", {"pattern": "**/*.py"}) == (False, "")
    assert secret(env, "Glob", {"pattern": "**/.env.example"}) == (False, "")


SECRET_BASH_DENIED = [
    "cat .env",
    "cat backend/.env.local",
    "source .env && env",
    "cat ~/.ssh/id_ed25519",
    "ls $HOME/.aws",
    "cat ${HOME}/.config/gh/hosts.yml",
    "cat ~/.docker/config.json",
    "cat ~/.netrc",
    "cat ~/.git-credentials",
    "cat ~/.config/git/credentials",
    "security find-generic-password -s foo",
    "security dump-keychain",
    "security find-internet-password -a x",
    "git credential fill",
    "head private/exports/degiro.csv",
    "ls ./private",
    "cat {home}/.ssh/config",
    "cat {root}/private/exports/x.csv",
]
SECRET_BASH_ALLOWED = [
    "cat .env.example",
    "ls -la",
    "git status",
    "cat backend/src/app/private_api.py",
    "ls /private/tmp/claude-501/x",
    "security --help",
    "make check",
]


@pytest.mark.parametrize("cmd", SECRET_BASH_DENIED)
def test_secret_bash_denied(env: Env, cmd: str) -> None:
    cmd = cmd.replace("{home}", str(env.home)).replace("{root}", str(env.root))
    assert secret(env, "Bash", {"command": cmd})[0], cmd


@pytest.mark.parametrize("cmd", SECRET_BASH_ALLOWED)
def test_secret_bash_allowed(env: Env, cmd: str) -> None:
    assert secret(env, "Bash", {"command": cmd}) == (False, ""), cmd


# ------------------------------------------------------------------ fail closed


@pytest.mark.parametrize("script", ["write_guard.py", "secret_read_guard.py"])
def test_fail_closed_on_malformed_input(env: Env, script: str) -> None:
    for stdin in ("not json", "", "[]", "null"):
        denied, reason = run_raw(script, env, stdin)
        assert denied and "failed closed" in reason, stdin


def test_fail_closed_when_not_in_a_git_repo(env: Env, tmp_path: Path) -> None:
    nogit = tmp_path / "nogit"
    nogit.mkdir()
    for script, tool in (("write_guard.py", "Write"), ("secret_read_guard.py", "Read")):
        denied, reason = run_hook(script, env, tool, {"file_path": str(nogit / "x")}, cwd=nogit)
        assert denied and "failed closed" in reason, script


def test_fail_closed_on_write_without_path(env: Env) -> None:
    assert run_hook("write_guard.py", env, "Write", {})[0]


def test_fail_closed_on_broken_config(env: Env, tmp_path: Path) -> None:
    broken = tmp_path / "hooks"
    broken.mkdir()
    for f in ("write_guard.py", "_common.py"):
        (broken / f).write_text((HOOKS / f).read_text())
    (broken / "guard-config.json").write_text("{")
    proc = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["python3", str(broken / "write_guard.py")],  # noqa: S607
        input=json.dumps(
            {
                "tool_name": "Write",
                "cwd": str(env.root),
                "tool_input": {"file_path": str(env.root / "a")},
            }
        ),
        capture_output=True,
        text=True,
        check=False,
    )
    assert "deny" in proc.stdout and "failed closed" in proc.stdout
