"""Merge queue: `make queue` (spec 00d, tickets 02 and 03), in throwaway git repos.

Each test copies the real Makefile and scripts into a fresh repository, installs the real
merge-queue ticket hooks (post-commit, post-rewrite) with pre-commit, creates task worktrees with
`make task-up`, marks them with `make ready` and runs `make queue` with a stub gate
(`QUEUE_GATE_CMD`) and a stub codegen (`QUEUE_CODEGEN_CMD`, `true` unless a test says
otherwise). It checks only outcomes: where `main` points, the commit graph, ticket and
parked files, the landing log, worktrees and the JSON summary.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

REPO = Path(__file__).resolve().parents[3]
COPIED = (
    "Makefile",
    "scripts/task_stack.py",
    "scripts/queue_ticket.py",
    "scripts/merge_queue.py",
    "scripts/merge-ff.sh",
    ".env.example",
    ".gitignore",
    ".gitattributes",
    "compose.yaml",
)
PRE_COMMIT = Path(sys.executable).parent / "pre-commit"
# Stub gate: fails when the checked tree contains a file named `gate-fail`.
PASSING_UNLESS_MARKED = "! test -e gate-fail"


ADR_INDEX = "docs/adr/README.md"
INDEX_HEAD = "# ADRs\n\n| # | Title | Status |\n| --- | --- | --- |\n"


def index_row(number: str, slug: str, title: str) -> str:
    return f"| [{number}]({number}-{slug}.md) | {title} | accepted |\n"


def adr_text(number: str, title: str, body: str = "Body.") -> str:
    return f"# {number}. {title}\n\n- **Status:** accepted\n\n{body}\n"


def git(cwd: Path, *args: str) -> str:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(cwd), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )
    return result.stdout.strip()


def make(
    cwd: Path, target: str, env: dict[str, str] | None = None, **variables: str
) -> subprocess.CompletedProcess[str]:
    args = [f"{name}={value}" for name, value in variables.items()]
    return subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["make", "--no-print-directory", target, *args],  # noqa: S607
        cwd=cwd,
        env={**os.environ, **(env or {})},
        capture_output=True,
        text=True,
        check=False,
        timeout=300,
    )


def queue(repo: Path, gate: str = PASSING_UNLESS_MARKED) -> subprocess.CompletedProcess[str]:
    return make(repo, "queue", env={"QUEUE_GATE_CMD": gate})


def summary(result: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    """The last stdout line is the machine-readable JSON summary."""
    return json.loads(result.stdout.strip().splitlines()[-1])


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("PRE_COMMIT_HOME", str(tmp_path / "pre-commit-home"))
    monkeypatch.setenv("QUEUE_CODEGEN_CMD", "true")
    root = (tmp_path / "main-repo").resolve()
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    git(root, "config", "commit.gpgsign", "false")
    for name in COPIED:
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / name, target)
    config = yaml.safe_load((REPO / ".pre-commit-config.yaml").read_text())
    local = next(r for r in config["repos"] if r["repo"] == "local")
    local["hooks"] = [h for h in local["hooks"] if h["id"] == "queue-ticket"]
    config["repos"] = [local]
    (root / ".pre-commit-config.yaml").write_text(yaml.safe_dump(config))
    (root / "shared.txt").write_text("one\ntwo\nthree\n")
    (root / "docs" / "adr").mkdir(parents=True)
    (root / ADR_INDEX).write_text(INDEX_HEAD + index_row("0010", "ten", "Ten"))
    (root / "docs" / "adr" / "0010-ten.md").write_text(adr_text("0010", "Ten"))
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "seed")
    subprocess.run(  # noqa: S603 (fixed argv, no shell)
        [str(PRE_COMMIT), "install", "-f", "--config", ".pre-commit-config.yaml"],
        cwd=root,
        check=True,
        capture_output=True,
        timeout=120,
    )
    return root


def task(repo: Path, name: str, slot: str = "1") -> Path:
    """`make task-up` for task `name` (e.g. 01-01-a); returns its worktree."""
    result = make(repo, "task-up", TASK=name, SLOT=slot)
    assert result.returncode == 0, result.stderr
    return repo / ".worktrees" / name[:5]


def commit(cwd: Path, path: str, text: str, message: str = "work") -> str:
    target = cwd / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    git(cwd, "add", "-A")
    git(cwd, "commit", "-q", "-m", message)
    return git(cwd, "rev-parse", "HEAD")


def remove(cwd: Path, path: str) -> str:
    git(cwd, "rm", "-q", path)
    git(cwd, "commit", "-q", "-m", f"remove {path}")
    return git(cwd, "rev-parse", "HEAD")


def ready(worktree: Path) -> None:
    result = make(worktree, "ready")
    assert result.returncode == 0, result.stderr


def advance_main(repo: Path, path: str = "main-only.txt", text: str = "main\n") -> str:
    """Land an unrelated commit on main (the test plays an earlier landing)."""
    side = repo / ".worktrees" / "side"
    git(repo, "worktree", "add", "-q", "--detach", str(side), "main")
    commit(side, path, text, "earlier landing")
    tip = git(side, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/heads/main", tip)
    git(repo, "worktree", "remove", "--force", str(side))
    return tip


def ticket(repo: Path, task_id: str) -> dict[str, Any]:
    return json.loads((repo / ".backlog" / "queue" / f"{task_id}.json").read_text())


def landing_log(repo: Path) -> list[dict[str, Any]]:
    path = repo / ".backlog" / "landing.log"
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def main_tip(repo: Path) -> str:
    return git(repo, "rev-parse", "main")


# --- landing ---------------------------------------------------------------------------------


def test_lands_a_ready_ticket_by_rebase_and_fast_forward(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "a.txt", "a\n")
    ready(wt)
    earlier = advance_main(repo)

    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    tip = main_tip(repo)
    assert git(repo, "rev-parse", "main~1") == earlier  # rebased onto the newer main
    assert git(repo, "show", f"{tip}:a.txt") == "a"
    assert git(repo, "rev-list", "--merges", "main") == ""
    assert not (repo / ".backlog" / "queue" / "01-01.json").exists()
    assert not wt.exists()  # task-down ran
    assert summary(result)["landed"][0]["task_id"] == "01-01"
    assert summary(result)["blocked"] is False
    (line,) = landing_log(repo)
    assert line["outcome"] == "landed"
    assert (line["task_id"], line["branch"]) == ("01-01", "task/01-01-a")
    assert (line["old_main"], line["new_main"]) == (earlier, tip)
    assert line["attempt_count"] == 0
    assert line["teardown"] == "ok"
    assert line["time"].endswith("Z")


def test_post_rewrite_hook_after_the_queue_rebase_does_not_stop_the_landing(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    first = commit(wt, "a.txt", "a\n")
    ready(wt)
    advance_main(repo)
    # The gate sees the ticket after the queue's rebase: hook rewrote it, the queue re-marked it.
    probe = f"python3 -c \"import json; t = json.load(open('{repo}/.backlog/queue/01-01.json')); "
    probe += "assert t['ready'] and t['head_sha'] != '" + first + "', t\""

    result = queue(repo, gate=probe)

    assert result.returncode == 0, result.stdout + result.stderr
    assert summary(result)["landed"][0]["task_id"] == "01-01"


def test_a_task_branch_with_a_merge_commit_lands_linear(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "a.txt", "a\n")
    git(wt, "switch", "-q", "-c", "topic", "HEAD~1")
    commit(wt, "b.txt", "b\n")
    git(wt, "switch", "-q", "task/01-01-a")
    git(wt, "merge", "-q", "--no-ff", "-m", "merge topic", "topic")
    commit(wt, "c.txt", "c\n")  # a merge runs no post-commit hook; this refreshes the ticket
    assert git(wt, "rev-list", "--merges", "--count", "HEAD") == "1"
    ready(wt)
    advance_main(repo)

    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert git(repo, "rev-list", "--merges", "main") == ""
    assert git(repo, "rev-list", "--min-parents=2", "--count", "main") == "0"
    assert git(repo, "show", "main:b.txt") == "b"


# --- gate failure, blocking, repair ----------------------------------------------------------


def test_gate_failure_does_not_land_records_failure_and_blocks_the_queue(repo: Path) -> None:
    failing = task(repo, "01-01-a", "1")
    commit(failing, "gate-fail", "x\n")
    ready(failing)
    other = task(repo, "01-02-b", "2")
    commit(other, "b.txt", "b\n")
    ready(other)
    before = main_tip(repo)

    result = queue(repo, gate="echo gate says no; ! test -e gate-fail")

    assert result.returncode != 0  # make turns any failure into 2
    assert main_tip(repo) == before  # neither ticket landed
    failed = ticket(repo, "01-01")
    assert failed["ready"] is False
    assert failed["attempt_count"] == 1
    assert failed["failure"]["kind"] == "gate"
    assert "gate says no" in failed["failure"]["output"]
    assert ticket(repo, "01-02")["ready"] is True
    out = summary(result)
    assert out["blocked"] is True
    assert [e["task_id"] for e in out["needs_repair"]] == ["01-01"]
    assert out["landed"] == []

    again = queue(repo)  # still blocked: the failed ticket is not ready yet
    assert again.returncode != 0
    assert summary(again)["blocked"] is True
    assert main_tip(repo) == before


def test_repaired_ticket_lands_first_then_the_next(repo: Path) -> None:
    failing = task(repo, "01-01-a", "1")
    commit(failing, "gate-fail", "x\n")
    ready(failing)
    other = task(repo, "01-02-b", "2")
    commit(other, "b.txt", "b\n")
    ready(other)
    assert queue(repo).returncode != 0

    remove(failing, "gate-fail")  # the repair round
    assert ticket(repo, "01-01")["attempt_count"] == 1  # the hook keeps the count
    ready(failing)
    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert [e["task_id"] for e in summary(result)["landed"]] == ["01-01", "01-02"]
    assert git(repo, "log", "--format=%s", "-3", "main").splitlines()[1] == "remove gate-fail"
    assert [e["outcome"] for e in landing_log(repo)] == ["needs-repair", "landed", "landed"]


def test_a_ticket_parks_after_two_failed_repair_rounds_and_the_queue_continues(
    repo: Path,
) -> None:
    failing = task(repo, "01-01-a", "1")
    commit(failing, "gate-fail", "x\n")
    ready(failing)
    other = task(repo, "01-02-b", "2")
    commit(other, "b.txt", "b\n")
    ready(other)
    assert queue(repo).returncode != 0  # initial attempt
    for round_ in (1, 2):
        commit(failing, f"repair-{round_}.txt", "not enough\n")
        ready(failing)
        result = queue(repo)
        if round_ == 1:
            assert result.returncode != 0
            assert ticket(repo, "01-01")["attempt_count"] == 2

    assert result.returncode == 0, result.stdout + result.stderr
    out = summary(result)
    assert [e["task_id"] for e in out["parked"]] == ["01-01"]
    assert [e["task_id"] for e in out["landed"]] == ["01-02"]
    assert out["blocked"] is False
    parked = json.loads((repo / ".backlog" / "parked" / "01-01.json").read_text())
    assert parked["attempt_count"] == 3
    assert parked["failure"]["kind"] == "gate"
    assert not (repo / ".backlog" / "queue" / "01-01.json").exists()
    assert failing.is_dir()  # kept for inspection
    assert git(repo, "show", "main:b.txt") == "b"
    assert "gate-fail" not in git(repo, "ls-tree", "--name-only", "main")
    outcomes = [e["outcome"] for e in landing_log(repo)]
    assert outcomes == ["needs-repair", "needs-repair", "parked", "landed"]


def test_rebase_conflict_aborts_records_files_and_blocks(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    head = commit(wt, "shared.txt", "one\nTASK\nthree\n")
    ready(wt)
    before = advance_main(repo, "shared.txt", "one\nMAIN\nthree\n")

    result = queue(repo)

    assert result.returncode != 0
    assert main_tip(repo) == before
    failed = ticket(repo, "01-01")
    assert failed["failure"]["kind"] == "conflict"
    assert failed["failure"]["files"] == ["shared.txt"]
    assert (failed["ready"], failed["attempt_count"], failed["head_sha"]) == (False, 1, head)
    assert git(wt, "rev-parse", "HEAD") == head  # rebase aborted, branch untouched
    assert git(wt, "symbolic-ref", "--short", "HEAD") == "task/01-01-a"
    assert git(wt, "status", "--porcelain") == ""
    out = summary(result)
    assert out["needs_repair"][0]["kind"] == "conflict"
    assert out["needs_repair"][0]["files"] == ["shared.txt"]
    assert out["blocked"] is True


def test_a_ticket_whose_head_is_not_the_branch_tip_is_skipped_as_stale(repo: Path) -> None:
    moved = task(repo, "01-01-a", "1")
    commit(moved, "a.txt", "a\n")
    ready(moved)
    git(moved, "update-ref", "refs/heads/task/01-01-a", "HEAD~1")  # moved without the hook
    other = task(repo, "01-02-b", "2")
    commit(other, "b.txt", "b\n")
    ready(other)

    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    out = summary(result)
    assert [e["task_id"] for e in out["stale"]] == ["01-01"]
    assert [e["task_id"] for e in out["landed"]] == ["01-02"]
    assert ticket(repo, "01-01")["ready"] is True  # untouched; the next commit refreshes it
    assert "a.txt" not in git(repo, "ls-tree", "--name-only", "main")


def test_nothing_ready_is_a_clean_exit(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "a.txt", "a\n")  # committed, not marked ready
    before = main_tip(repo)
    result = queue(repo)
    assert result.returncode == 0, result.stdout + result.stderr
    assert main_tip(repo) == before
    assert summary(result) == {"landed": [], "needs_repair": [], "parked": [], "stale": [],
                               "errors": [], "blocked": False, "lock_held": False}  # fmt: skip


# --- one queue per machine, crash safety ----------------------------------------------------


def start_stalled_queue(repo: Path, marker: Path) -> subprocess.Popen[str]:
    """A queue whose gate signals `marker` and then hangs."""
    return subprocess.Popen(
        ["make", "--no-print-directory", "queue"],  # noqa: S607
        cwd=repo,
        env={**os.environ, "QUEUE_GATE_CMD": f"touch {marker}; sleep 60"},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )


def wait_for(path: Path, proc: subprocess.Popen[str]) -> None:
    deadline = time.monotonic() + 60
    while not path.exists():
        assert proc.poll() is None, proc.communicate()
        assert time.monotonic() < deadline, "the queue never reached the stall"
        time.sleep(0.1)


def kill(proc: subprocess.Popen[str]) -> None:
    os.killpg(proc.pid, signal.SIGKILL)
    proc.wait(timeout=30)


def test_a_second_queue_refuses_to_start(repo: Path, tmp_path: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "a.txt", "a\n")
    ready(wt)
    marker = tmp_path / "in-gate"
    first = start_stalled_queue(repo, marker)
    try:
        wait_for(marker, first)
        second = queue(repo)
    finally:
        kill(first)

    assert second.returncode != 0
    assert "another merge queue is running" in second.stderr
    assert "pid " in second.stderr
    assert summary(second)["lock_held"] is True
    assert summary(second)["landed"] == []


def test_crash_during_the_gate_leaves_main_unchanged_and_the_next_run_resumes(
    repo: Path, tmp_path: Path
) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "a.txt", "a\n")
    ready(wt)
    before = advance_main(repo)
    marker = tmp_path / "in-gate"
    crashed = start_stalled_queue(repo, marker)
    wait_for(marker, crashed)
    kill(crashed)  # the lock dies with its owner

    assert main_tip(repo) == before
    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert summary(result)["landed"][0]["task_id"] == "01-01"
    assert git(repo, "rev-parse", "main~1") == before
    assert git(repo, "show", "main:a.txt") == "a"


STALL_HOOK = """#!/bin/sh
# Test wrapper: run the real {hook} hook, then hang inside the queue's rebase when
# QUEUE_TEST_STALL is set ({when}).
input=$(cat)
printf '%s\\n' "$input" | "$(dirname "$0")/{hook}.real" "$@"
if [ -n "$QUEUE_TEST_STALL" ] && {when}; then
  touch "$QUEUE_TEST_STALL"
  sleep 60
fi
"""


@pytest.mark.parametrize(
    ("hook", "when"),
    [
        ("post-commit", "! git symbolic-ref -q HEAD >/dev/null"),  # mid-pick, HEAD detached
        ("post-rewrite", "true"),  # the hook has already withdrawn readiness
    ],
)
def test_crash_inside_the_rebase_is_undone_and_resumed(
    repo: Path, tmp_path: Path, hook: str, when: str
) -> None:
    hooks = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-path", "hooks"))
    (hooks / hook).rename(hooks / f"{hook}.real")
    (hooks / hook).write_text(STALL_HOOK.format(hook=hook, when=when))
    (hooks / hook).chmod(0o755)
    wt = task(repo, "01-01-a")
    commit(wt, "a.txt", "a\n")
    ready(wt)
    before = advance_main(repo)
    marker = tmp_path / "in-rebase"
    crashed = subprocess.Popen(
        ["make", "--no-print-directory", "queue"],  # noqa: S607
        cwd=repo,
        env={**os.environ, "QUEUE_TEST_STALL": str(marker), "QUEUE_GATE_CMD": "true"},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    wait_for(marker, crashed)
    kill(crashed)
    assert main_tip(repo) == before

    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "crashed run" in result.stdout
    assert summary(result)["landed"][0]["task_id"] == "01-01"
    assert git(repo, "rev-parse", "main~1") == before
    assert git(repo, "show", "main:a.txt") == "a"
    assert git(repo, "rev-list", "--merges", "main") == ""


def test_queue_status_shows_the_blocking_ticket(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "gate-fail", "x\n")
    ready(wt)
    queue(repo)
    result = make(repo, "queue-status")
    assert result.returncode == 0, result.stderr
    assert "01-01" in result.stdout and "failure=gate" in result.stdout
    assert "blocked by 01-01" in result.stdout
    assert "no queue running" in result.stdout


def test_the_queue_rebase_ignores_remembered_resolutions(repo: Path) -> None:
    git(repo, "config", "rerere.enabled", "true")
    git(repo, "config", "rerere.autoUpdate", "true")
    wt = task(repo, "01-01-a")
    head = commit(wt, "shared.txt", "one\nTASK\nthree\n")
    ready(wt)
    advance_main(repo, "shared.txt", "one\nMAIN\nthree\n")
    # Record a resolution of exactly this conflict in a scratch worktree.
    scratch = repo / ".worktrees" / "scratch"
    git(repo, "worktree", "add", "-q", "--detach", str(scratch), head)
    merge = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(scratch), "merge", "-q", "main"],  # noqa: S607
        capture_output=True,
        check=False,
        timeout=60,
    )
    assert merge.returncode != 0
    (scratch / "shared.txt").write_text("one\nRESOLVED\nthree\n")
    git(scratch, "add", "shared.txt")
    git(scratch, "commit", "-q", "--no-edit")
    git(repo, "worktree", "remove", "--force", str(scratch))

    result = queue(repo)

    assert result.returncode != 0
    assert ticket(repo, "01-01")["failure"]["files"] == ["shared.txt"]
    assert git(wt, "rev-parse", "HEAD") == head


# --- derived files and ADR renumbering (ticket 03) -------------------------------------------


REGENERATED = ["chore(queue): regenerate derived files", "work", "earlier landing"]


def add_adr(wt: Path, number: str, slug: str, title: str, body: str = "Body.") -> None:
    """Commit a new ADR and its index row, the way an implementer does."""
    (wt / "docs" / "adr" / f"{number}-{slug}.md").write_text(adr_text(number, title, body))
    with (wt / ADR_INDEX).open("a") as handle:
        handle.write(index_row(number, slug, title))
    git(wt, "add", "-A")
    git(wt, "commit", "-q", "-m", f"docs(adr): {number} {title}")


def subjects(repo: Path, count: int) -> list[str]:
    return git(repo, "log", "--format=%s", f"-{count}", "main").splitlines()


def test_two_tasks_adding_adr_0011_the_second_lands_as_0012(repo: Path) -> None:
    first = task(repo, "01-01-a", "1")
    add_adr(first, "0011", "alpha", "Alpha")
    commit(first, "docs/a.md", "See [ADR 0011](adr/0011-alpha.md).\n")
    ready(first)
    second = task(repo, "01-02-b", "2")
    add_adr(second, "0011", "beta", "Beta", "Builds on ADR 0010 and [0010](0010-ten.md).")
    commit(second, "docs/b.md", "See [ADR 0011](adr/0011-beta.md); ADR 0010 stays.\n")
    ready(second)

    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert [e["task_id"] for e in summary(result)["landed"]] == ["01-01", "01-02"]
    adrs = git(repo, "ls-tree", "--name-only", "main", "docs/adr/").splitlines()
    assert adrs == [
        "docs/adr/0010-ten.md",
        "docs/adr/0011-alpha.md",
        "docs/adr/0012-beta.md",
        "docs/adr/README.md",
    ]
    assert git(repo, "show", "main:docs/adr/0011-alpha.md") == adr_text("0011", "Alpha").strip()
    assert (
        git(repo, "show", "main:docs/adr/0012-beta.md")
        == adr_text("0012", "Beta", "Builds on ADR 0010 and [0010](0010-ten.md).").strip()
    )
    assert git(repo, "show", "main:docs/a.md") == "See [ADR 0011](adr/0011-alpha.md)."
    b_doc = "See [ADR 0012](adr/0012-beta.md); ADR 0010 stays."
    assert git(repo, "show", "main:docs/b.md") == b_doc
    rows = [("0010", "ten", "Ten"), ("0011", "alpha", "Alpha"), ("0012", "beta", "Beta")]
    index = INDEX_HEAD + "".join(index_row(*row) for row in rows)
    assert git(repo, "show", f"main:{ADR_INDEX}") + "\n" == index
    assert subjects(repo, 1) == ["docs(queue): renumber ADR 0011 to 0012"]
    assert git(repo, "rev-list", "--merges", "main") == ""


def test_two_clashing_adrs_in_one_task_are_renumbered_in_order(repo: Path) -> None:
    earlier = task(repo, "01-01-a", "1")
    add_adr(earlier, "0011", "main-one", "Main one")
    ready(earlier)
    assert queue(repo).returncode == 0
    wt = task(repo, "01-02-b", "2")
    git(wt, "reset", "-q", "--keep", "main~1")  # the task started before 0011 landed
    add_adr(wt, "0011", "first", "First")
    add_adr(wt, "0012", "second", "Second", "Follows ADR 0011.")
    links = "[a](adr/0011-first.md) [b](adr/0012-second.md)"
    commit(wt, "docs/b.md", f"ADR 0011 then ADR 0012: {links}\n")
    ready(wt)

    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    adrs = git(repo, "ls-tree", "--name-only", "main", "docs/adr/").splitlines()
    assert adrs[1:4] == [
        "docs/adr/0011-main-one.md",
        "docs/adr/0012-first.md",
        "docs/adr/0013-second.md",
    ]
    assert git(repo, "show", "main:docs/b.md") == (
        "ADR 0012 then ADR 0013: [a](adr/0012-first.md) [b](adr/0013-second.md)"
    )
    assert (
        git(repo, "show", "main:docs/adr/0013-second.md")
        == adr_text("0013", "Second", "Follows ADR 0012.").strip()
    )
    rows = git(repo, "show", f"main:{ADR_INDEX}").splitlines()[5:]
    expected = [
        ("0011", "main-one", "Main one"),
        ("0012", "first", "First"),
        ("0013", "second", "Second"),
    ]
    assert rows == [index_row(*row).strip() for row in expected]
    assert subjects(repo, 1) == ["docs(queue): renumber ADRs 0011, 0012 to 0012, 0013"]


def test_an_adr_without_a_clash_lands_without_a_queue_commit(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    add_adr(wt, "0011", "alpha", "Alpha")
    ready(wt)
    advance_main(repo)

    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert subjects(repo, 2) == ["docs(adr): 0011 Alpha", "earlier landing"]
    assert git(repo, "show", "main:docs/adr/0011-alpha.md") == adr_text("0011", "Alpha").strip()


def test_codegen_runs_after_the_rebase_and_its_output_lands_before_the_gate(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "task.txt", "task\n")
    ready(wt)
    advance_main(repo)  # main-only.txt
    codegen = "cat main-only.txt task.txt > openapi.json"
    gate = 'test -e openapi.json && test -z "$(git status --porcelain)"'

    result = make(repo, "queue", env={"QUEUE_CODEGEN_CMD": codegen, "QUEUE_GATE_CMD": gate})

    assert result.returncode == 0, result.stdout + result.stderr
    assert git(repo, "show", "main:openapi.json") == "main\ntask"
    assert subjects(repo, 3) == REGENERATED
    assert git(repo, "rev-list", "--merges", "main") == ""


def test_codegen_without_changes_adds_no_commit(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    head = commit(wt, "task.txt", "task\n")
    ready(wt)

    result = make(
        repo,
        "queue",
        env={"QUEUE_CODEGEN_CMD": "cat task.txt > /dev/null", "QUEUE_GATE_CMD": "true"},
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert main_tip(repo) == head


def test_a_codegen_failure_is_recorded_and_blocks_the_queue(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "task.txt", "task\n")
    ready(wt)
    before = main_tip(repo)

    codegen = "echo half > openapi.json; echo boom; exit 3"
    result = make(repo, "queue", env={"QUEUE_CODEGEN_CMD": codegen})

    assert result.returncode != 0
    assert main_tip(repo) == before
    failed = ticket(repo, "01-01")
    assert (failed["ready"], failed["attempt_count"]) == (False, 1)
    assert failed["failure"]["kind"] == "codegen"
    assert failed["failure"]["exit_code"] == 3
    assert "boom" in failed["failure"]["output"]
    assert git(wt, "status", "--porcelain") == ""  # partial output shelved in a stash
    assert "queue" in git(wt, "stash", "list")
    assert summary(result)["blocked"] is True


def test_crash_after_a_queue_commit_is_resumed(repo: Path, tmp_path: Path) -> None:
    hooks = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-path", "hooks"))
    (hooks / "post-commit").rename(hooks / "post-commit.real")
    when = "git log -1 --format=%s | grep -q '^chore(queue)'"
    (hooks / "post-commit").write_text(STALL_HOOK.format(hook="post-commit", when=when))
    (hooks / "post-commit").chmod(0o755)
    wt = task(repo, "01-01-a")
    commit(wt, "task.txt", "task\n")
    ready(wt)
    before = advance_main(repo)
    marker = tmp_path / "in-commit"
    crashed = subprocess.Popen(
        ["make", "--no-print-directory", "queue"],  # noqa: S607
        cwd=repo,
        env={
            **os.environ,
            "QUEUE_TEST_STALL": str(marker),
            "QUEUE_GATE_CMD": "true",
            "QUEUE_CODEGEN_CMD": "cat task.txt > openapi.json",
        },
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    wait_for(marker, crashed)
    kill(crashed)
    assert main_tip(repo) == before
    assert ticket(repo, "01-01")["ready"] is False  # the hook withdrew it before the stall

    result = make(
        repo,
        "queue",
        env={"QUEUE_CODEGEN_CMD": "cat task.txt > openapi.json", "QUEUE_GATE_CMD": "true"},
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert summary(result)["landed"][0]["task_id"] == "01-01"
    assert subjects(repo, 3) == REGENERATED
