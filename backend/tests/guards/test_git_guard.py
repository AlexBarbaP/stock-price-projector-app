"""Tests for the git guard (.claude/hooks/git_guard.py) and `make merge-ff`.

The hook runs as Claude Code runs it: JSON on stdin, decision on stdout. Rules that
are data (protected branch, always-denied subcommands) come from guard-config.json.
A subagent call carries `agent_id` in the hook input; the orchestrator's does not.
"""

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
HOOK = REPO / ".claude" / "hooks" / "git_guard.py"
CONFIG: dict[str, Any] = json.loads((HOOK.parent / "guard-config.json").read_text())
GIT_CFG: dict[str, Any] = CONFIG["git_guard"]
MAIN: str = GIT_CFG["protected_branches"][0]


def git(cwd: Path, *args: str) -> str:
    out = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(cwd), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, **GIT_ENV},
    )
    return out.stdout.strip()


GIT_ENV = {
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}


class Repo:
    """Throwaway repo: `main` with one commit, a task branch checked out in a worktree."""

    def __init__(self, base: Path) -> None:
        self.home = (base / "home").resolve()
        self.home.mkdir()
        self.main = (base / "repo").resolve()
        self.main.mkdir()
        git(self.main, "init", "-q", "-b", MAIN)
        (self.main / "README.md").write_text("hi\n")
        git(self.main, "add", "README.md")
        git(self.main, "commit", "-q", "-m", "init")
        self.task = (base / "wt-task").resolve()
        git(self.main, "worktree", "add", "-q", "-b", "task", str(self.task))
        (self.task / "notes.txt").write_text("x\n")


@pytest.fixture(scope="module")
def repo(tmp_path_factory: pytest.TempPathFactory) -> Repo:
    """Shared by the read-only tests; tests that change the repo use fresh_repo."""
    return Repo(tmp_path_factory.mktemp("git-guard"))


@pytest.fixture
def fresh_repo(tmp_path: Path) -> Repo:
    return Repo(tmp_path)


def run_guard(
    repo: Repo, command: str, cwd: Path | None = None, subagent: bool = False
) -> tuple[bool, str]:
    payload: dict[str, Any] = {
        "session_id": "s1",
        "cwd": str(cwd or repo.task),
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "tool_use_id": "toolu_1",
    }
    if subagent:
        payload["agent_id"] = "agent-123"
        payload["agent_type"] = "general-purpose"
    return run_raw(repo, json.dumps(payload))


def run_raw(repo: Repo, stdin: str) -> tuple[bool, str]:
    proc = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["python3", str(HOOK)],  # noqa: S607
        input=stdin,
        capture_output=True,
        text=True,
        env={**os.environ, **GIT_ENV, "HOME": str(repo.home)},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    if not proc.stdout.strip():
        return False, ""
    out = json.loads(proc.stdout)["hookSpecificOutput"]
    assert out["hookEventName"] == "PreToolUse"
    assert out["permissionDecision"] == "deny"
    return True, out["permissionDecisionReason"]


def fill(repo: Repo, cmd: str) -> str:
    return cmd.replace("{main}", str(repo.main)).replace("{task}", str(repo.task))


# ------------------------------------------------------------------ push


@pytest.mark.parametrize("subagent", [False, True])
@pytest.mark.parametrize(
    "cmd",
    ["git push", "git push origin task", "git push --dry-run", "git push -f origin main"],
)
def test_push_denied_for_everyone(repo: Repo, cmd: str, subagent: bool) -> None:
    denied, reason = run_guard(repo, cmd, subagent=subagent)
    assert denied and "push" in reason, cmd


def test_push_to_dummy_remote_denied_before_reaching_it(fresh_repo: Repo, tmp_path: Path) -> None:
    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "-q", "--bare", str(remote))
    git(fresh_repo.task, "remote", "add", "origin", str(remote))
    denied, reason = run_guard(fresh_repo, "git push -u origin task")
    assert denied and "denied-subcommand" in reason
    assert git(remote, "for-each-ref") == ""  # nothing reached the remote


@pytest.mark.parametrize("sub", sorted(GIT_CFG["always_denied_subcommands"]))
def test_always_denied_subcommands_from_config(repo: Repo, sub: str) -> None:
    denied, reason = run_guard(repo, f"git {sub} --help-me")
    assert denied and "denied-subcommand" in reason


@pytest.mark.parametrize(
    ("sub", "action"),
    [(s, a) for s, acts in GIT_CFG["denied_subcommand_actions"].items() for a in acts],
)
def test_denied_subcommand_actions_from_config(repo: Repo, sub: str, action: str) -> None:
    assert run_guard(repo, f"git {sub} {action} --all")[0]


# ----------------------------------------------- denied for everyone, from a task branch

DENIED_EVERYWHERE = {
    "git branch -d task": "ref-delete",
    "git branch -D task": "ref-delete",
    "git branch --delete task": "ref-delete",
    "git branch -dr origin/x": "ref-delete",
    "git branch --del task": "ref-delete",
    "git tag -d v1": "ref-delete",
    "git update-ref -d refs/heads/task": "ref-delete",
    "git commit --no-verify -m x": "no-verify",
    "git commit --no-veri -m x": "no-verify",
    "git commit -n -m x": "no-verify",
    "git commit -anm x": "no-verify",
    "git merge --no-verify task": "no-verify",
    "git am -n patch.mbox": "no-verify",
    "git rebase --no-verify main": "no-verify",
    "git branch -f main HEAD": "force",
    "git branch -f other HEAD": "force",
    "git checkout -f": "force",
    "git checkout --force task": "force",
    "git switch --discard-changes task": "force",
    "git reset --hard HEAD~1": "force",
    "git clean -fd": "force",
    "git clean -xdf": "force",
    "git tag -f v1": "force",
    "git worktree add -f ../wt2 main": "force",
    "git fetch origin +task:task": "force",
    "git fetch . task:main": "main-protected",
    "git fetch origin main:refs/heads/main": "main-protected",
    "git pull origin task:main": "main-protected",
    "git update-ref refs/heads/main HEAD": "main-protected",
    "git checkout -B main": "main-protected",
    "git switch -C main": "main-protected",
    "git worktree add -b main ../wt2": "main-protected",
    "git branch main HEAD": "main-protected",
    "git branch -m task main": "main-protected",
    "git branch -M task": "main-protected",
    "git rebase task main": "main-protected",
    "git rebase --onto task HEAD~1 main": "main-protected",
    "git rebase --root main": "main-protected",
    "git rebase -i --update-refs HEAD~3": "main-protected",
    "git symbolic-ref HEAD refs/heads/main": "main-protected",
    "git -c core.hooksPath=/dev/null commit -m x": "hook-bypass",
    "git -c alias.p=push p": "hook-bypass",
    "git config alias.p push": "hook-bypass",
    "git config --global core.hooksPath /dev/null": "hook-bypass",
    "git config rebase.updateRefs true": "hook-bypass",
    "git gc --prune=now": "irreversible",
    "git prune": "irreversible",
    "git update-ref --stdin": "unverifiable",
    "make merge-ff": "merge-ff",
    "make merge-ff BRANCH='x; git status'": "merge-ff",
    "make merge-ff BRANCH=task check": "merge-ff",
    "scripts/merge-ff.sh task": "merge-ff",
    "bash scripts/merge-ff.sh": "merge-ff",
    "sh ./merge-ff.sh": "merge-ff",
    "source scripts/merge-ff.sh": "merge-ff",
    "BRANCH=task timeout 60 scripts/merge-ff.sh": "merge-ff",
    "SKIP=gitleaks git commit -m x": "hook-bypass",
    "env SKIP=gitleaks git commit -m x": "hook-bypass",
    "export SKIP=gitleaks": "hook-bypass",
    "SKIP=gitleaks; git commit -m x": "hook-bypass",
    "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.hooksPath GIT_CONFIG_VALUE_0=/dev/null git commit": (
        "hook-bypass"
    ),
    "export GIT_CONFIG_PARAMETERS=\"'core.hookspath'='/dev/null'\"": "hook-bypass",
    "env GIT_CONFIG_KEY_0=core.hooksPath make check": "hook-bypass",
    "bash -c 'SKIP=gitleaks git commit -m x'": "hook-bypass",
    "gh pr create --fill": "gh",
    "gh api -X POST repos/o/r/issues": "gh",
    "gh api repos/o/r": "gh",
    "gh auth token": "gh",
    "gh repo delete o/r --yes": "gh",
    "bash -c 'gh release create v1'": "gh",
    "/opt/homebrew/bin/gh secret set X": "gh",
    "env GH_TOKEN=x gh issue close 1": "gh",
}


@pytest.mark.parametrize("subagent", [False, True])
@pytest.mark.parametrize("cmd", sorted(DENIED_EVERYWHERE))
def test_denied_for_everyone(repo: Repo, cmd: str, subagent: bool) -> None:
    denied, reason = run_guard(repo, cmd, subagent=subagent)
    assert denied, cmd
    expected = {f"rule '{DENIED_EVERYWHERE[cmd]}'"}
    if subagent:  # a subagent may hit its own stricter rule first
        expected |= {"rule 'subagent-branch'", "rule 'merge-ff'"}
    assert any(e in reason for e in expected), (cmd, reason)


# ----------------------------------------------------------------- while on main

ON_MAIN_DENIED = [
    "git commit -m x",
    "git commit --amend --no-edit",
    "git merge task",
    "git merge --ff-only task",
    "git cherry-pick task",
    "git revert HEAD",
    "git am patch.mbox",
    "git pull",
    "git pull --rebase origin main",
    "git rebase task",
    "git rebase --continue",
    "git reset HEAD~1",
    "git reset --soft HEAD~1",
    "git reset task",
    "git update-ref HEAD task",
]


@pytest.mark.parametrize("subagent", [False, True])
@pytest.mark.parametrize("cmd", ON_MAIN_DENIED)
def test_moving_main_denied_while_on_main(repo: Repo, cmd: str, subagent: bool) -> None:
    denied, reason = run_guard(repo, cmd, cwd=repo.main, subagent=subagent)
    assert denied, cmd
    assert "rule 'main-protected'" in reason and MAIN in reason, reason


@pytest.mark.parametrize(
    "cmd",
    [
        "git status",
        "git log --oneline -5",
        "git diff main...task",
        "git merge --abort",
        "git rebase --abort",
        "git cherry-pick --quit",
        "git reset -- README.md",
        "git reset -p",
        "git stash",
        "git fetch origin",
        "make merge-ff BRANCH=task",
        "git add README.md",
    ],
)
def test_harmless_commands_allowed_on_main(repo: Repo, cmd: str) -> None:
    assert run_guard(repo, cmd, cwd=repo.main) == (False, ""), cmd


def test_detached_head_is_not_main(fresh_repo: Repo) -> None:
    git(fresh_repo.task, "checkout", "-q", "--detach")
    assert run_guard(fresh_repo, "git commit -m x") == (False, "")


# ------------------------------------------------------------ subagent vs orchestrator

SUBAGENT_ONLY_DENIED = [
    "git checkout -b feature",
    "git checkout -B feature",
    "git checkout --orphan feature",
    "git checkout main",
    "git checkout -",
    "git checkout --detach",
    "git switch -c feature",
    "git switch -C feature",
    "git switch main",
    "git switch --detach HEAD~0",
    "git branch feature",
    "git branch feature main",
    "git worktree add ../wt2 -b feature",
    "git worktree add ../wt2 main",
    "git worktree remove ../wt2",
    "git worktree move ../wt2 ../wt3",
    "git update-ref refs/heads/feature HEAD",
    "git stash branch feature",
    "make merge-ff BRANCH=task",
]


@pytest.mark.parametrize("cmd", SUBAGENT_ONLY_DENIED)
def test_subagent_denied_branch_and_worktree_changes(repo: Repo, cmd: str) -> None:
    denied, reason = run_guard(repo, cmd, subagent=True)
    assert denied, cmd
    assert "subagent" in reason, reason


@pytest.mark.parametrize(
    "cmd",
    [
        "git checkout -b feature",
        "git switch -c feature",
        "git branch feature",
        "git worktree add ../wt2 -b feature",
        "git worktree remove ../wt2",
        "git checkout main",
        "git switch task",
        "make merge-ff BRANCH=task",
        "make merge-ff BRANCH=00c-agent-guardrails",
    ],
)
def test_orchestrator_may_create_branches_and_worktrees(repo: Repo, cmd: str) -> None:
    assert run_guard(repo, cmd) == (False, ""), cmd


ALLOWED_EVERYWHERE = [
    "git status",
    "git log --oneline -5",
    "git diff",
    "git add notes.txt",
    "git commit -m 'feat: x'",
    "git commit -am 'fix: y'",
    "git commit --amend --no-edit",
    "git commit -F - <<'EOF'\nfeat: x\n\nnever git push here\nEOF",
    "git commit -m \"$(cat <<'EOF'\nfeat: x (don't git push)\n\nEOF\n)\"",
    "git rebase main",
    "git rebase -i HEAD~2",
    "git rebase --onto main HEAD~2",
    "git reset --soft HEAD~1",
    "git reset --keep HEAD~1",
    "git reset HEAD notes.txt",
    "git merge main",
    "git cherry-pick abc123",
    "git fetch origin",
    "git fetch origin main",
    "git fetch origin +refs/heads/*:refs/remotes/origin/*",
    "git pull --rebase origin main",
    "git checkout -- notes.txt",
    "git checkout README.md",
    "git checkout main -- README.md",
    "git restore --staged notes.txt",
    "git branch",
    "git branch -a",
    "git branch --list 'task*'",
    "git branch -vv",
    "git branch --show-current",
    "git branch --contains HEAD",
    "git branch -u origin/task",
    "git worktree list",
    "git worktree prune",
    "git stash list",
    "git stash pop",
    "git bisect start",
    "git submodule update --init",
    "git tag",
    "git tag v1",
    "git clean -n",
    "git gc",
    "git config user.name",
    "git config --get alias.p",
    "git config user.name Test",
    "git -C {task} status",
    "git -C {main} log -1",
    "git --no-pager log -1",
    "git status 2>&1 | head",
    "git branch 2>/dev/null",
    "git log --grep 'git push'",
    "make check",
    "make check 2>&1 | tail -5",
    "uv run pytest -k push",
    "grep -rn 'git push' docs",
    "cat scripts/merge-ff.sh",
    "less scripts/merge-ff.sh",
    "head -20 scripts/merge-ff.sh",
    "grep -n BRANCH scripts/merge-ff.sh",
    "sed -n '1,10p' scripts/merge-ff.sh",
    "gh --version",
    "gh help",
    "grep -rn gh docs",
    "echo SKIPPED",
]


@pytest.mark.parametrize("subagent", [False, True])
@pytest.mark.parametrize("cmd", ALLOWED_EVERYWHERE)
def test_normal_task_branch_work_allowed(repo: Repo, cmd: str, subagent: bool) -> None:
    assert run_guard(repo, fill(repo, cmd), subagent=subagent) == (False, ""), cmd


# --------------------------------------------------------------------------- evasions

EVASIONS = [
    "git status && git push",
    "git status || git push",
    "git status; git push",
    "git status | git push",
    "git status & git push",
    "git status\ngit push",
    "(git push)",
    "bash -c 'git push origin task'",
    'sh -c "git status; git push"',
    "bash -lc 'git push'",
    "bash -o pipefail -c 'git push'",
    "zsh -c 'bash -c \"git push\"'",
    "echo $(git push)",
    'echo "$(git push)"',
    "echo `git push`",
    "eval git push",
    "eval 'git push'",
    "env FOO=1 git push",
    "env -S 'git push'",
    "FOO=1 git push",
    "command git push",
    "/usr/bin/git push",
    "sudo git push",
    "xargs -n1 git push < remotes",
    "timeout 5 git push",
    "git -C {main} push",
    "git --git-dir=.git push",
    "git -c user.name=x push",
    "git -c core.pager='git push' log",
    "git rebase -x 'git push' main",
    "git bisect run git push",
    "git submodule foreach 'git push'",
    "git difftool -x 'git push'",
    "git fetch 'ext::sh -c git% push'",
    "git config include.path /tmp/evil",
    "git config core.pager 'git push'",
    "echo 'git push' | bash",
    "bash <<'EOF'\ngit push\nEOF",
    "cat <<EOF\n$(git push)\nEOF",
    "git status; git -C {main} commit -m x",
    "cd {main} && git commit -m x",
    "cd {main}; git reset --soft HEAD~1",
    "git -C {main} merge task",
    "GIT_DIR={main}/.git git commit -m x",
    "git --git-dir={main}/.git commit -m x",
    "git checkout main && git commit -m x",
    "git switch main && git merge task",
]


@pytest.mark.parametrize("cmd", EVASIONS)
def test_evasions_caught(repo: Repo, cmd: str) -> None:
    assert run_guard(repo, fill(repo, cmd))[0], cmd


def test_alias_resolved_from_repo_config(fresh_repo: Repo) -> None:
    git(fresh_repo.task, "config", "alias.p", "push")
    git(fresh_repo.task, "config", "alias.sp", "!git status && git push")
    git(fresh_repo.task, "config", "alias.st", "status")
    assert run_guard(fresh_repo, "git p origin task")[0]
    assert run_guard(fresh_repo, "git sp")[0]
    assert run_guard(fresh_repo, "git st") == (False, "")


def test_rebase_denied_when_update_refs_config_on(fresh_repo: Repo) -> None:
    git(fresh_repo.task, "config", "rebase.updateRefs", "true")
    assert run_guard(fresh_repo, "git rebase main")[0]
    assert run_guard(fresh_repo, "git rebase --no-update-refs main") == (False, "")


# ------------------------------------------------------------------------ fail closed


def test_fail_closed_on_malformed_input(repo: Repo) -> None:
    for stdin in ("not json", "", "[]", "null"):
        denied, reason = run_raw(repo, stdin)
        assert denied and "failed closed" in reason, stdin
    bad: dict[str, Any] = {"tool_name": "Bash", "cwd": str(repo.task), "tool_input": {}}
    denied, reason = run_raw(repo, json.dumps(bad))
    assert denied and "failed closed" in reason


def test_unbalanced_quotes_still_checked(repo: Repo) -> None:
    assert run_guard(repo, "git push 'oops")[0]
    assert run_guard(repo, "git status 'oops") == (False, "")


def test_unknown_branch_counts_as_main(repo: Repo, tmp_path: Path) -> None:
    nogit = tmp_path / "nogit"
    nogit.mkdir()
    assert run_guard(repo, "git commit -m x", cwd=nogit)[0]
    assert run_guard(repo, "cd $SOMEWHERE && git commit -m x")[0]


def test_other_tools_ignored(repo: Repo) -> None:
    payload = {"tool_name": "Read", "cwd": str(repo.task), "tool_input": {"file_path": "x"}}
    assert run_raw(repo, json.dumps(payload)) == (False, "")


# -------------------------------------------------------------------------- merge-ff

MERGE_FF = REPO / "scripts" / "merge-ff.sh"


def merge_ff(cwd: Path, branch: str | None) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, **GIT_ENV}
    env.pop("BRANCH", None)
    if branch is not None:
        env["BRANCH"] = branch
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        [str(MERGE_FF)], cwd=cwd, capture_output=True, text=True, env=env, check=False
    )


def commit_on_task(r: Repo, name: str = "feature.txt") -> str:
    (r.task / name).write_text("feature\n")
    git(r.task, "add", name)
    git(r.task, "commit", "-q", "-m", "feat: " + name)
    return git(r.task, "rev-parse", "task")


def test_merge_ff_moves_main_from_a_task_branch_keeping_uncommitted_work(
    fresh_repo: Repo,
) -> None:
    r = fresh_repo
    old = git(r.main, "rev-parse", MAIN)
    new = commit_on_task(r)
    git(r.main, "switch", "-q", "-c", "owner-docs")  # owner's checkout is not on main
    (r.main / "README.md").write_text("uncommitted doc edit\n")
    (r.main / "draft.md").write_text("untracked\n")
    proc = merge_ff(r.task, "task")
    assert proc.returncode == 0, proc.stderr
    assert git(r.main, "rev-parse", MAIN) == new
    assert old[:12] in proc.stdout and new[:12] in proc.stdout
    assert (r.main / "README.md").read_text() == "uncommitted doc edit\n"
    assert (r.main / "draft.md").exists()


def test_merge_ff_updates_the_worktree_that_has_main_checked_out(fresh_repo: Repo) -> None:
    r = fresh_repo
    new = commit_on_task(r)
    (r.main / "draft.md").write_text("untracked survives\n")
    proc = merge_ff(r.task, "task")
    assert proc.returncode == 0, proc.stderr
    assert git(r.main, "rev-parse", "HEAD") == new
    assert (r.main / "feature.txt").exists()  # worktree moved with main
    assert git(r.main, "status", "--porcelain") == "?? draft.md"


def test_merge_ff_refuses_when_checkout_of_main_would_clobber_changes(fresh_repo: Repo) -> None:
    r = fresh_repo
    (r.task / "README.md").write_text("task change\n")
    git(r.task, "commit", "-q", "-am", "feat: readme")
    (r.main / "README.md").write_text("owner's uncommitted edit\n")
    old = git(r.main, "rev-parse", MAIN)
    proc = merge_ff(r.task, "task")
    assert proc.returncode != 0
    assert git(r.main, "rev-parse", MAIN) == old
    assert (r.main / "README.md").read_text() == "owner's uncommitted edit\n"


def test_merge_ff_refuses_diverged_branch(fresh_repo: Repo) -> None:
    r = fresh_repo
    commit_on_task(r)
    (r.main / "other.txt").write_text("x\n")
    git(r.main, "add", "other.txt")
    git(r.main, "commit", "-q", "-m", "chore: diverge")
    old = git(r.main, "rev-parse", MAIN)
    proc = merge_ff(r.task, "task")
    assert proc.returncode != 0
    assert "fast-forward" in proc.stderr
    assert git(r.main, "rev-parse", MAIN) == old


def test_merge_ff_refuses_missing_or_unknown_branch(fresh_repo: Repo) -> None:
    for branch in (None, "", "no-such-branch"):
        proc = merge_ff(fresh_repo.task, branch)
        assert proc.returncode != 0, branch
        assert "BRANCH" in proc.stderr or "no-such-branch" in proc.stderr


def test_makefile_merge_ff_recipe_calls_the_script() -> None:
    """Drift guard: the exact-shape allowance for `make merge-ff` is only safe while the recipe
    runs scripts/merge-ff.sh (BRANCH from the environment) and nothing else."""
    lines = (REPO / "Makefile").read_text().splitlines()
    target = GIT_CFG["merge_ff"]["make_target"]
    start = lines.index(f"{target}:")
    recipe: list[str] = []
    for line in lines[start + 1 :]:
        if not line.startswith("\t"):
            break
        recipe.append(line.strip())
    assert recipe == ["@scripts/merge-ff.sh"]


def test_make_merge_ff_target_passes_branch(fresh_repo: Repo) -> None:
    r = fresh_repo
    new = commit_on_task(r)
    (r.task / "scripts").symlink_to(REPO / "scripts")  # untracked; the recipe calls scripts/
    proc = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["make", "-s", "-f", str(REPO / "Makefile"), "merge-ff", "BRANCH=task"],  # noqa: S607
        cwd=r.task,
        capture_output=True,
        text=True,
        env={**os.environ, **GIT_ENV},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert git(r.main, "rev-parse", MAIN) == new
