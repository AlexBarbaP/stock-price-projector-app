"""Merge queue: `make queue` (spec 00d, tickets 02 and 03), in throwaway git repos.

Each test copies the real Makefile and scripts into a fresh repository, installs the real
merge-queue ticket hooks (post-commit, post-rewrite) with pre-commit, creates task worktrees with
`make task-up`, marks them with `make ready` and runs `make queue`. The queue takes no command
from its environment: like the real one it runs main's committed `scripts/check.sh` (here a stub
that runs `stub-gate.sh` next to the repository) and the branch's `make codegen` (here the
Makefile's codegen recipe runs `stub-codegen.sh`, `true` unless a test says otherwise). It checks
only outcomes: where `main` points, the commit graph, ticket and parked files, the landing log,
worktrees and the JSON summary.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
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


def set_gate(repo: Path, script: str) -> None:
    """What main's stub scripts/check.sh runs (in the task worktree)."""
    (repo.parent / "stub-gate.sh").write_text(script + "\n")


def set_codegen(repo: Path, script: str) -> None:
    """What the stub `make codegen` recipe runs (in the task worktree)."""
    (repo.parent / "stub-codegen.sh").write_text(script + "\n")


def queue(repo: Path, gate: str = PASSING_UNLESS_MARKED) -> subprocess.CompletedProcess[str]:
    set_gate(repo, gate)
    return make(repo, "queue")


def summary(result: subprocess.CompletedProcess[str]) -> dict[str, Any]:
    """The last stdout line is the machine-readable JSON summary."""
    return json.loads(result.stdout.strip().splitlines()[-1])


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("PRE_COMMIT_HOME", str(tmp_path / "pre-commit-home"))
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
    stubs = root.parent
    set_gate(root, PASSING_UNLESS_MARKED)
    set_codegen(root, "true")
    check = root / "scripts" / "check.sh"
    check.write_text(f"#!/bin/sh\n# Test stub gate.\nexec /bin/sh '{stubs}/stub-gate.sh'\n")
    check.chmod(0o755)
    makefile = root / "Makefile"
    stub_codegen = f"codegen:\n\t@/bin/sh '{stubs}/stub-codegen.sh'\n"
    text, count = re.subn(r"^codegen:\n(?:\t.*\n)+", stub_codegen, makefile.read_text(), flags=re.M)
    assert count == 1
    makefile.write_text(text)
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
    assert line["commits"] == [tip]
    assert line["gate"] == "pass"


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


def test_a_task_branch_with_a_merge_commit_lands_linear_never_as_a_merge(repo: Path) -> None:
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


def test_a_branch_whose_merge_cannot_be_replayed_linearly_does_not_land(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "shared.txt", "one\nA\nthree\n")
    git(wt, "switch", "-q", "-c", "topic", "HEAD~1")
    commit(wt, "shared.txt", "one\nB\nthree\n")
    git(wt, "switch", "-q", "task/01-01-a")
    merge = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(wt), "merge", "-q", "topic"],  # noqa: S607
        capture_output=True,
        check=False,
        timeout=60,
    )
    assert merge.returncode != 0  # resolved by hand below
    (wt / "shared.txt").write_text("one\nAB\nthree\n")
    git(wt, "add", "shared.txt")
    git(wt, "commit", "-q", "--no-edit")
    commit(wt, "c.txt", "c\n")
    ready(wt)
    before = advance_main(repo)

    result = queue(repo)

    assert result.returncode != 0
    assert main_tip(repo) == before
    assert git(repo, "rev-list", "--merges", "main") == ""
    assert ticket(repo, "01-01")["failure"]["kind"] == "conflict"


# --- the gate comes from main ----------------------------------------------------------------


def test_the_gate_is_mains_check_script_not_the_branchs(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "gate-fail", "x\n")  # main's gate fails on this
    commit(wt, "scripts/check.sh", "#!/bin/sh\nexit 0\n", "weaken the gate")
    ready(wt)
    before = main_tip(repo)

    result = queue(repo)

    assert result.returncode != 0
    assert main_tip(repo) == before
    assert ticket(repo, "01-01")["failure"]["kind"] == "gate"


def test_queue_gate_and_codegen_environment_overrides_are_ignored(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "gate-fail", "x\n")
    ready(wt)
    before = main_tip(repo)
    set_gate(repo, PASSING_UNLESS_MARKED)

    result = make(repo, "queue", env={"QUEUE_GATE_CMD": "true", "QUEUE_CODEGEN_CMD": "true"})

    assert result.returncode != 0
    assert main_tip(repo) == before
    assert ticket(repo, "01-01")["failure"]["kind"] == "gate"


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
    (entry,) = out["needs_repair"]
    assert entry["branch"] == "task/01-01-a"
    assert entry["worktree_path"] == str(failing)
    assert entry["kind"] == "gate"
    assert entry["files"] == []
    assert entry["stash"] is None
    assert "gate says no" in entry["output_tail"]
    assert out["blocked_by"] == {
        "task_id": "01-01",
        "branch": "task/01-01-a",
        "worktree_path": str(failing),
        "ready": False,
        "attempt_count": 1,
    }
    assert out["landed"] == []

    again = queue(repo)  # still blocked: the failed ticket is not ready yet
    assert again.returncode != 0
    assert summary(again)["blocked"] is True
    assert summary(again)["blocked_by"]["task_id"] == "01-01"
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
                               "errors": [], "blocked": False, "blocked_by": None,
                               "lock_held": False}  # fmt: skip


# --- one queue per machine, crash safety ----------------------------------------------------


def start_stalled_queue(repo: Path, marker: Path) -> subprocess.Popen[str]:
    """A queue whose gate signals `marker` and then hangs."""
    set_gate(repo, f"touch {marker}; sleep 60")
    return subprocess.Popen(
        ["make", "--no-print-directory", "queue"],  # noqa: S607
        cwd=repo,
        env=dict(os.environ),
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
    set_gate(repo, "true")
    crashed = subprocess.Popen(
        ["make", "--no-print-directory", "queue"],  # noqa: S607
        cwd=repo,
        env={**os.environ, "QUEUE_TEST_STALL": str(marker)},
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
    set_codegen(repo, "cat main-only.txt task.txt > openapi.json")

    result = queue(repo, gate='test -e openapi.json && test -z "$(git status --porcelain)"')

    assert result.returncode == 0, result.stdout + result.stderr
    assert git(repo, "show", "main:openapi.json") == "main\ntask"
    assert subjects(repo, 3) == REGENERATED
    assert git(repo, "rev-list", "--merges", "main") == ""


def test_codegen_without_changes_adds_no_commit(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    head = commit(wt, "task.txt", "task\n")
    ready(wt)

    set_codegen(repo, "cat task.txt > /dev/null")
    result = queue(repo, gate="true")

    assert result.returncode == 0, result.stdout + result.stderr
    assert main_tip(repo) == head


def test_a_codegen_failure_is_recorded_and_blocks_the_queue(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "task.txt", "task\n")
    ready(wt)
    before = main_tip(repo)

    set_codegen(repo, "echo half > openapi.json; echo boom; exit 3")
    result = queue(repo)

    assert result.returncode != 0
    assert main_tip(repo) == before
    failed = ticket(repo, "01-01")
    assert (failed["ready"], failed["attempt_count"]) == (False, 1)
    assert failed["failure"]["kind"] == "codegen"
    assert failed["failure"]["exit_code"] == 2  # make's exit for a failed recipe
    assert "boom" in failed["failure"]["output"]
    assert git(wt, "status", "--porcelain") == ""  # partial output stashed
    assert "queue: codegen output" in git(wt, "stash", "list")
    stash = failed["failure"]["stash"]
    assert summary(result)["needs_repair"][0]["stash"] == stash
    git(wt, "stash", "apply", "-q", stash)  # how the repair gets it back
    assert (wt / "openapi.json").read_text() == "half\n"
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
    set_codegen(repo, "cat task.txt > openapi.json")
    set_gate(repo, "true")
    crashed = subprocess.Popen(
        ["make", "--no-print-directory", "queue"],  # noqa: S607
        cwd=repo,
        env={**os.environ, "QUEUE_TEST_STALL": str(marker)},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    wait_for(marker, crashed)
    kill(crashed)
    assert main_tip(repo) == before
    assert ticket(repo, "01-01")["ready"] is False  # the hook withdrew it before the stall

    result = queue(repo, gate="true")

    assert result.returncode == 0, result.stdout + result.stderr
    assert summary(result)["landed"][0]["task_id"] == "01-01"
    assert subjects(repo, 3) == REGENERATED


# --- queue faults are not the ticket's fault -------------------------------------------------


def test_merge_ff_refusing_a_non_fast_forward_lands_nothing_and_counts_no_attempt(
    repo: Path,
) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "a.txt", "a\n")
    ready(wt)
    # During the gate main moves on (as if someone else landed): no longer a fast-forward.
    sneak = (
        f"t=$(git -C {repo} commit-tree -p main -m sneaky 'main^{{tree}}') && "
        f"git -C {repo} update-ref refs/heads/main $t"
    )

    result = queue(repo, gate=sneak)

    assert result.returncode != 0
    out = summary(result)
    assert out["landed"] == []
    assert "merge-ff" in out["errors"][0]["error"]
    assert git(repo, "log", "-1", "--format=%s", "main") == "sneaky"
    assert "a.txt" not in git(repo, "ls-tree", "--name-only", "main")
    assert ticket(repo, "01-01")["attempt_count"] == 0
    assert ticket(repo, "01-01")["ready"] is True  # the next run retries it
    assert not (repo / ".backlog" / "queue-inflight.json").exists()
    assert landing_log(repo)[-1]["outcome"] == "error"


def test_a_branch_that_moves_during_the_gate_does_not_land(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "a.txt", "a\n")
    ready(wt)
    before = main_tip(repo)

    result = queue(repo, gate="git commit -q --allow-empty -m 'after the gate started'")

    assert result.returncode != 0
    assert main_tip(repo) == before
    out = summary(result)
    assert out["landed"] == [] and out["needs_repair"] == []
    assert "moved" in out["errors"][0]["error"]
    failed = ticket(repo, "01-01")
    assert failed["attempt_count"] == 0
    assert failed["ready"] is False  # the new commit withdrew readiness; nothing ungated lands


def test_a_missing_gate_on_main_is_a_queue_error_and_the_worktree_is_restored(
    repo: Path,
) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "a.txt", "a\n")
    ready(wt)
    side = repo / ".worktrees" / "side"
    git(repo, "worktree", "add", "-q", "--detach", str(side), "main")
    remove(side, "scripts/check.sh")
    git(repo, "update-ref", "refs/heads/main", git(side, "rev-parse", "HEAD"))
    git(repo, "worktree", "remove", "--force", str(side))
    before = main_tip(repo)

    result = queue(repo)

    assert result.returncode != 0
    assert main_tip(repo) == before
    out = summary(result)
    assert "scripts/check.sh" in out["errors"][0]["error"]
    assert out["needs_repair"] == [] and out["blocked"] is False
    current = ticket(repo, "01-01")
    assert (current["attempt_count"], current["ready"]) == (0, True)
    assert "failure" not in current
    assert git(wt, "status", "--porcelain") == ""
    assert not (repo / ".backlog" / "queue-inflight.json").exists()


def test_a_dirty_worktree_is_a_ticket_failure_of_kind_dirty(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "a.txt", "a\n")
    ready(wt)
    (wt / "scratch.txt").write_text("uncommitted\n")
    before = main_tip(repo)

    result = queue(repo)

    assert result.returncode != 0
    assert main_tip(repo) == before
    failed = ticket(repo, "01-01")
    assert failed["failure"]["kind"] == "dirty"
    assert failed["failure"]["files"] == ["scratch.txt"]
    assert failed["attempt_count"] == 1
    assert (wt / "scratch.txt").exists()  # nothing touched


def test_leftovers_of_a_crashed_queue_step_are_stashed_not_charged_to_the_ticket(
    repo: Path, tmp_path: Path
) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, "a.txt", "a\n")
    ready(wt)
    marker = tmp_path / "in-codegen"
    set_codegen(repo, f"echo half > openapi.json; touch {marker}; sleep 60")
    crashed = subprocess.Popen(
        ["make", "--no-print-directory", "queue"],  # noqa: S607
        cwd=repo,
        env=dict(os.environ),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    wait_for(marker, crashed)
    kill(crashed)
    assert (wt / "openapi.json").exists()  # the queue's own half-written output

    set_codegen(repo, "true")
    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert summary(result)["landed"][0]["task_id"] == "01-01"
    assert landing_log(repo)[-1]["attempt_count"] == 0
    assert "queue: leftovers" in git(repo, "stash", "list")
    assert "openapi.json" not in git(repo, "ls-tree", "--name-only", "main")


STALL_AFTER_FAST_FORWARD = """#!/bin/sh
if [ -n "$QUEUE_TEST_STALL" ]; then touch "$QUEUE_TEST_STALL"; sleep 60; fi
"""


def test_a_crash_after_the_fast_forward_is_finished_by_the_next_run(
    repo: Path, tmp_path: Path
) -> None:
    hooks = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-path", "hooks"))
    # post-merge runs inside `make merge-ff` (main is checked out in the repo), after main moved.
    (hooks / "post-merge").write_text(STALL_AFTER_FAST_FORWARD)
    (hooks / "post-merge").chmod(0o755)
    wt = task(repo, "01-01-a")
    head = commit(wt, "a.txt", "a\n")
    ready(wt)
    before = main_tip(repo)
    marker = tmp_path / "in-merge-ff"
    set_gate(repo, "true")
    crashed = subprocess.Popen(
        ["make", "--no-print-directory", "queue"],  # noqa: S607
        cwd=repo,
        env={**os.environ, "QUEUE_TEST_STALL": str(marker)},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    wait_for(marker, crashed)
    kill(crashed)
    assert main_tip(repo) == head  # main moved; nothing after it ran
    assert (repo / ".backlog" / "queue" / "01-01.json").exists()
    assert landing_log(repo) == []

    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert summary(result)["landed"][0]["task_id"] == "01-01"
    (line,) = landing_log(repo)
    assert (line["outcome"], line["old_main"], line["new_main"]) == ("landed", before, head)
    assert line["commits"] == [head]
    assert not (repo / ".backlog" / "queue" / "01-01.json").exists()
    assert not (repo / ".backlog" / "queue-inflight.json").exists()
    assert not wt.exists()


def test_a_blocker_whose_worktree_is_gone_is_parked_as_stale_blocker(repo: Path) -> None:
    failing = task(repo, "01-01-a", "1")
    commit(failing, "gate-fail", "x\n")
    ready(failing)
    other = task(repo, "01-02-b", "2")
    commit(other, "b.txt", "b\n")
    ready(other)
    assert queue(repo).returncode != 0
    git(repo, "worktree", "remove", "--force", str(failing))

    result = queue(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    out = summary(result)
    assert [(e["task_id"], e["kind"]) for e in out["parked"]] == [("01-01", "stale-blocker")]
    assert [e["task_id"] for e in out["landed"]] == ["01-02"]
    parked = json.loads((repo / ".backlog" / "parked" / "01-01.json").read_text())
    assert parked["failure"]["kind"] == "stale-blocker"
    assert "worktree" in parked["failure"]["reason"]
    assert not (repo / ".backlog" / "queue" / "01-01.json").exists()
    assert [e["outcome"] for e in landing_log(repo)] == ["needs-repair", "parked", "landed"]


def test_queue_status_reads_the_lock_holder_without_taking_the_lock(repo: Path) -> None:
    lock = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    lock = lock / "merge-queue.lock"
    lock.write_text("pid 999999 since 2026-01-01T00:00:00Z\n")  # a dead holder's line
    lock.chmod(0o444)  # status must only read it
    try:
        idle = make(repo, "queue-status")
    finally:
        lock.chmod(0o644)
    assert idle.returncode == 0, idle.stderr
    assert "no queue running" in idle.stdout

    lock.write_text(f"pid {os.getpid()} since 2026-01-01T00:00:00Z\n")
    with lock.open("a") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)  # a queue holds it
        busy = make(repo, "queue-status")
    assert busy.returncode == 0, busy.stderr
    assert f"queue running (pid {os.getpid()}" in busy.stdout


def test_a_finished_queue_leaves_no_holder_line(repo: Path) -> None:
    assert queue(repo).returncode == 0
    result = make(repo, "queue-status")
    assert "no queue running" in result.stdout


# --- ADR index after the union merge ---------------------------------------------------------


def test_a_union_merged_index_with_a_duplicate_row_fails_as_renumber(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    commit(wt, ADR_INDEX, INDEX_HEAD + index_row("0010", "ten", "Ten, edited by the task"))
    ready(wt)
    main_index = INDEX_HEAD + index_row("0010", "ten", "Ten, edited on main")
    before = advance_main(repo, ADR_INDEX, main_index)

    result = queue(repo)

    assert result.returncode != 0
    assert main_tip(repo) == before
    failed = ticket(repo, "01-01")["failure"]
    assert failed["kind"] == "renumber"
    assert failed["files"] == [ADR_INDEX]
    assert "0010" in failed["output"]


def test_an_index_row_linking_a_missing_adr_fails_as_renumber(repo: Path) -> None:
    wt = task(repo, "01-01-a")
    rows = index_row("0010", "ten", "Ten") + index_row("0011", "ghost", "Ghost")
    commit(wt, ADR_INDEX, INDEX_HEAD + rows)
    ready(wt)
    before = main_tip(repo)

    result = queue(repo)

    assert result.returncode != 0
    assert main_tip(repo) == before
    assert ticket(repo, "01-01")["failure"]["kind"] == "renumber"
    assert "0011-ghost.md" in ticket(repo, "01-01")["failure"]["output"]
