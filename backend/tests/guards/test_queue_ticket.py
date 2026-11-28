"""Post-commit merge-queue ticket and `make ready` (spec 00c, ticket 03), in throwaway git repos."""

import fcntl
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts" / "queue_ticket.py"
BRANCH = "task/00c-03-ticket-hook"
FIELDS = {
    "task_id",
    "spec_id",
    "branch",
    "worktree_path",
    "head_sha",
    "ready",
    "timestamp",
    "attempt_count",
}


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(cwd), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return result.stdout.strip()


def script(cwd: Path, command: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        [sys.executable, str(SCRIPT), command],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def commit(cwd: Path, name: str) -> None:
    """Commit a file and run the post-commit step the way the hook does."""
    (cwd / name).write_text(name)
    git(cwd, "add", name)
    git(cwd, "commit", "-q", "-m", name)
    assert script(cwd, "write").returncode == 0


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = (tmp_path / "main-repo").resolve()
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    git(root, "config", "commit.gpgsign", "false")
    (root / "seed").write_text("seed")
    git(root, "add", "seed")
    git(root, "commit", "-q", "-m", "seed")
    git(root, "switch", "-q", "-c", BRANCH)
    return root


def tickets(root: Path) -> list[Path]:
    return sorted((root / ".backlog" / "queue").glob("*.json"))


def read(path: Path) -> dict[str, object]:
    return json.loads(path.read_text())


def test_task_branch_commit_writes_one_ticket_with_all_fields(repo: Path) -> None:
    commit(repo, "a")
    [path] = tickets(repo)
    ticket = read(path)
    assert path.name == "00c-03.json"
    assert set(ticket) == FIELDS
    assert ticket["task_id"] == "00c-03"
    assert ticket["spec_id"] == "00c"
    assert ticket["branch"] == BRANCH
    assert ticket["worktree_path"] == str(repo)
    assert ticket["head_sha"] == git(repo, "rev-parse", "HEAD")
    assert ticket["ready"] is False
    assert ticket["attempt_count"] == 0
    assert str(ticket["timestamp"]).endswith("Z")


def test_new_commit_replaces_ticket_keeps_attempts_and_resets_ready(repo: Path) -> None:
    commit(repo, "a")
    assert script(repo, "ready").returncode == 0
    [path] = tickets(repo)
    ticket = read(path)
    ticket["attempt_count"] = 2
    path.write_text(json.dumps(ticket))
    commit(repo, "b")
    [path] = tickets(repo)
    replaced = read(path)
    assert replaced["head_sha"] == git(repo, "rev-parse", "HEAD")
    assert replaced["ready"] is False
    assert replaced["attempt_count"] == 2
    assert not list(path.parent.glob("*.tmp*"))


def test_ready_marks_ticket_ready_for_current_head(repo: Path) -> None:
    commit(repo, "a")
    result = script(repo, "ready")
    assert result.returncode == 0
    assert read(tickets(repo)[0])["ready"] is True


def test_ready_refuses_when_head_moved_without_a_ticket_refresh(repo: Path) -> None:
    commit(repo, "a")
    (repo / "b").write_text("b")
    git(repo, "add", "b")
    git(repo, "commit", "-q", "-m", "b")  # hook not run: ticket is stale
    result = script(repo, "ready")
    assert result.returncode != 0
    assert "commit first" in result.stderr
    assert read(tickets(repo)[0])["ready"] is False


def edit_main(repo: Path, name: str, text: str) -> None:
    """Commit `text` to `name` on main (an earlier landing), then return to the task branch."""
    git(repo, "switch", "-q", "main")
    (repo / name).write_text(text)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", f"main {name}")
    git(repo, "switch", "-q", BRANCH)


def test_ready_refuses_and_names_the_files_when_head_would_conflict_with_main(
    repo: Path,
) -> None:
    edit_main(repo, "seed", "main side")
    edit_main(repo, "other", "main side")
    (repo / "seed").write_text("task side")  # content conflict
    (repo / "other").write_text("task side")  # add/add conflict
    git(repo, "add", "seed", "other")
    git(repo, "commit", "-q", "-m", "task side")
    assert script(repo, "write").returncode == 0
    main_before = git(repo, "rev-parse", "main")
    result = script(repo, "ready")
    assert result.returncode == 1
    assert "would conflict with main" in result.stderr
    assert "other, seed" in result.stderr
    assert read(tickets(repo)[0])["ready"] is False
    assert git(repo, "rev-parse", "main") == main_before
    assert git(repo, "status", "--porcelain", "--untracked-files=no") == ""


def test_ready_passes_when_main_moved_without_a_conflict(repo: Path) -> None:
    edit_main(repo, "main-only", "main side")
    commit(repo, "a")
    assert script(repo, "ready").returncode == 0
    assert read(tickets(repo)[0])["ready"] is True


def test_ready_refuses_without_a_ticket(repo: Path) -> None:
    result = script(repo, "ready")
    assert result.returncode != 0
    assert "no ticket" in result.stderr


def test_commit_on_main_writes_no_ticket(repo: Path) -> None:
    git(repo, "switch", "-q", "main")
    commit(repo, "a")
    assert tickets(repo) == []


def test_non_convention_branch_writes_no_ticket_and_exits_zero(repo: Path) -> None:
    git(repo, "switch", "-q", "-c", "feature/whatever")
    (repo / "a").write_text("a")
    git(repo, "add", "a")
    git(repo, "commit", "-q", "-m", "a")
    result = script(repo, "write")
    assert result.returncode == 0
    assert "no ticket" in result.stderr
    assert tickets(repo) == []


def test_linked_worktree_commit_writes_ticket_in_main_repo(repo: Path, tmp_path: Path) -> None:
    git(repo, "switch", "-q", "main")
    wt = (tmp_path / "wt").resolve()
    git(repo, "worktree", "add", "-q", "-b", "task/01-02-other", str(wt))
    commit(wt, "a")
    [path] = tickets(repo)
    assert not (wt / ".backlog").exists()
    ticket = read(path)
    assert path.name == "01-02.json"
    assert ticket["spec_id"] == "01"
    assert ticket["worktree_path"] == str(wt)
    assert ticket["head_sha"] == git(wt, "rev-parse", "HEAD")
    assert script(wt, "ready").returncode == 0
    assert read(path)["ready"] is True


def test_ready_updates_the_timestamp(repo: Path) -> None:
    commit(repo, "a")
    [path] = tickets(repo)
    ticket = read(path)
    ticket["timestamp"] = "2000-01-01T00:00:00Z"
    path.write_text(json.dumps(ticket))
    assert script(repo, "ready").returncode == 0
    assert read(path)["timestamp"] != "2000-01-01T00:00:00Z"


def test_ready_outside_a_repository_fails_with_a_clear_message(tmp_path: Path) -> None:
    nogit = tmp_path / "nogit"
    nogit.mkdir()
    result = script(nogit, "ready")
    assert result.returncode == 1
    assert result.stderr.startswith("make ready:"), result.stderr
    assert "Traceback" not in result.stderr


def test_other_branch_with_the_same_task_id_does_not_take_over_the_ticket(repo: Path) -> None:
    commit(repo, "a")
    git(repo, "switch", "-q", "-c", "task/00c-03-other-slug")
    (repo / "b").write_text("b")
    git(repo, "add", "b")
    git(repo, "commit", "-q", "-m", "b")
    result = script(repo, "write")
    assert result.returncode == 0
    assert "WARNING" in result.stderr and BRANCH in result.stderr
    [path] = tickets(repo)
    assert read(path)["branch"] == BRANCH
    refused = script(repo, "ready")
    assert refused.returncode == 1
    assert "belongs to" in refused.stderr
    assert read(path)["ready"] is False


def test_unwritable_queue_warns_loudly_and_never_fails_the_commit(repo: Path) -> None:
    commit(repo, "a")
    queue = repo / ".backlog" / "queue"
    queue.chmod(0o500)
    try:
        (repo / "b").write_text("b")
        git(repo, "add", "b")
        git(repo, "commit", "-q", "-m", "b")
        result = script(repo, "write")
    finally:
        queue.chmod(0o700)
    assert result.returncode == 0
    assert "NOT written" in result.stderr
    assert str(queue / "00c-03.json") in result.stderr


@pytest.mark.parametrize("command", ["write", "ready"])
def test_write_and_ready_wait_for_the_queue_lock(repo: Path, command: str) -> None:
    commit(repo, "a")
    lock = repo / ".backlog" / "queue" / ".lock"
    with lock.open("a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        proc = subprocess.Popen(  # noqa: S603 (fixed argv, no shell)
            [sys.executable, str(SCRIPT), command],
            cwd=repo,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        time.sleep(1.0)
        assert proc.poll() is None, "ran without taking the queue lock"
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    assert proc.wait(timeout=30) == 0
    assert tickets(repo) == [repo / ".backlog" / "queue" / "00c-03.json"]


def _hooks_available() -> bool:
    return shutil.which("pre-commit") is not None


def install_hooks(repo: Path, tmp_path: Path, stages: set[str]) -> dict[str, str]:
    """Install the committed pre-commit config, keeping only local hooks of the given stages
    (the others need network or tools). Returns the env to run git with."""
    (repo / "scripts").mkdir()
    shutil.copy(SCRIPT, repo / "scripts" / "queue_ticket.py")
    config = yaml.safe_load((REPO / ".pre-commit-config.yaml").read_text())
    local = next(r for r in config["repos"] if r["repo"] == "local")
    local["hooks"] = [h for h in local["hooks"] if stages & set(h.get("stages", []))]
    assert local["hooks"], f"no {stages} hook in .pre-commit-config.yaml"
    config["repos"] = [local]
    (repo / ".pre-commit-config.yaml").write_text(yaml.safe_dump(config))
    git(repo, "add", ".")
    git(repo, "commit", "-q", "-m", "tooling")
    env = {**os.environ, "PRE_COMMIT_HOME": str(tmp_path / "pc-home")}
    subprocess.run(
        ["pre-commit", "install", "--config", ".pre-commit-config.yaml"],  # noqa: S607
        cwd=repo,
        env=env,
        check=True,
        capture_output=True,
        timeout=120,
    )
    return env


def git_env(cwd: Path, env: dict[str, str], *args: str) -> str:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(cwd), *args],  # noqa: S607
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    return result.stdout.strip()


@pytest.mark.skipif(not _hooks_available(), reason="pre-commit not on PATH")
def test_pre_commit_config_installs_post_commit_hook_that_writes_tickets(
    repo: Path, tmp_path: Path
) -> None:
    env = install_hooks(repo, tmp_path, {"post-commit"})
    assert (repo / ".git" / "hooks" / "post-commit").exists()
    assert (repo / ".git" / "hooks" / "pre-commit").exists()
    wt = (tmp_path / "wt").resolve()
    git(repo, "worktree", "add", "-q", "-b", "task/02-01-via-hook", str(wt))
    (wt / "x").write_text("x")
    git(wt, "add", "x")
    git_env(wt, env, "commit", "-q", "-m", "x")
    ticket = read(repo / ".backlog" / "queue" / "02-01.json")
    assert ticket["head_sha"] == git(wt, "rev-parse", "HEAD")
    assert ticket["worktree_path"] == str(wt)


@pytest.mark.skipif(not _hooks_available(), reason="pre-commit not on PATH")
def test_rebase_and_amend_refresh_the_ticket_via_post_rewrite(repo: Path, tmp_path: Path) -> None:
    git(repo, "switch", "-q", "main")
    env = install_hooks(repo, tmp_path, {"post-commit", "post-rewrite"})  # tooling on main
    assert (repo / ".git" / "hooks" / "post-rewrite").exists()
    git(repo, "switch", "-q", "-C", BRANCH)
    path = repo / ".backlog" / "queue" / "00c-03.json"
    (repo / "a").write_text("a")
    git(repo, "add", "a")
    git_env(repo, env, "commit", "-q", "-m", "a")
    assert script(repo, "ready").returncode == 0
    git(repo, "switch", "-q", "main")
    (repo / "m").write_text("m")
    git(repo, "add", "m")
    git_env(repo, env, "commit", "-q", "-m", "m")
    git(repo, "switch", "-q", BRANCH)

    git_env(repo, env, "rebase", "-q", "main")
    ticket = read(path)
    assert ticket["head_sha"] == git(repo, "rev-parse", "HEAD")
    assert ticket["branch"] == BRANCH
    assert ticket["ready"] is False
    assert script(repo, "ready").returncode == 0

    git_env(repo, env, "commit", "-q", "--amend", "-m", "a amended")
    ticket = read(path)
    assert ticket["head_sha"] == git(repo, "rev-parse", "HEAD")
    assert ticket["ready"] is False
    assert script(repo, "ready").returncode == 0


def test_commit_on_a_parked_task_writes_no_live_ticket(repo: Path) -> None:
    """A parked task's commits must not re-enter the queue with a fresh attempt count."""
    commit(repo, "a")
    queue = repo / ".backlog" / "queue"
    parked = repo / ".backlog" / "parked"
    parked.mkdir(parents=True)
    (queue / "00c-03.json").rename(parked / "00c-03.json")  # what the merge queue does

    (repo / "b").write_text("b")
    git(repo, "add", "b")
    git(repo, "commit", "-q", "-m", "b")
    result = script(repo, "write")

    assert result.returncode == 0  # a post-commit hook never fails the commit
    assert tickets(repo) == []
    assert "WARNING" in result.stderr and "parked" in result.stderr
    assert "task-down" in result.stderr
