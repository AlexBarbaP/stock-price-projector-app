"""Post-commit merge-queue ticket and `make ready` (spec 00c, ticket 03), in throwaway git repos."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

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


def _hooks_available() -> bool:
    return shutil.which("pre-commit") is not None


@pytest.mark.skipif(not _hooks_available(), reason="pre-commit not on PATH")
def test_pre_commit_config_installs_post_commit_hook_that_writes_tickets(
    repo: Path, tmp_path: Path
) -> None:
    (repo / "scripts").mkdir()
    shutil.copy(SCRIPT, repo / "scripts" / "queue_ticket.py")
    shutil.copy(REPO / ".pre-commit-config.yaml", repo / ".pre-commit-config.yaml")
    # Keep only the local post-commit hook: the others need network or tools.
    import yaml

    config = yaml.safe_load((repo / ".pre-commit-config.yaml").read_text())
    local = next(r for r in config["repos"] if r["repo"] == "local")
    local["hooks"] = [h for h in local["hooks"] if "post-commit" in h.get("stages", [])]
    assert local["hooks"], "no post-commit hook in .pre-commit-config.yaml"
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
    assert (repo / ".git" / "hooks" / "post-commit").exists()
    assert (repo / ".git" / "hooks" / "pre-commit").exists()
    wt = (tmp_path / "wt").resolve()
    git(repo, "worktree", "add", "-q", "-b", "task/02-01-via-hook", str(wt))
    (wt / "x").write_text("x")
    git(wt, "add", "x")
    subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(wt), "commit", "-q", "-m", "x"],  # noqa: S607
        env=env,
        check=True,
        capture_output=True,
        timeout=120,
    )
    ticket = read(repo / ".backlog" / "queue" / "02-01.json")
    assert ticket["head_sha"] == git(wt, "rev-parse", "HEAD")
    assert ticket["worktree_path"] == str(wt)
