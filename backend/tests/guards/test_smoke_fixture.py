"""The smoke fixture plan (`fixtures/smoke/`, spec 00e ticket 06) is valid for `scripts/backlog.py`.

The fixture is copied into a throwaway git repository; the real repository's `.backlog/` is
never touched. The supervised smoke `/build` itself is manual (see the fixture's README).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from tests.guards.backlog_isolation import leaks, snapshot

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts" / "backlog.py"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "smoke"


def run_backlog(cwd: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["python3", str(SCRIPT), *args],  # noqa: S607
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    payload: dict[str, Any] = json.loads(result.stdout.strip().splitlines()[-1])
    return result.returncode, payload


def test_smoke_plan_parses_and_frontier_respects_limits(tmp_path: Path) -> None:
    root = (tmp_path / "repo").resolve()
    shutil.copytree(FIXTURE / "docs", root / "docs")
    subprocess.run(["git", "-C", str(root), "init", "-q", "-b", "main"], check=True)  # noqa: S603, S607

    code, state = run_backlog(root, "init", "90")
    assert code == 0, state

    code, frontier = run_backlog(root, "next", "90")
    assert code == 0, frontier
    started = sorted(item["id"] for item in frontier["start"])
    # 02 waits for 01; at most one `schema` and one `ui` task start together.
    assert started == ["01", "03", "04"]
    flags = {item["id"]: (item["ui"], item["schema"]) for item in frontier["start"]}
    assert flags["03"] == (True, False)
    assert flags["04"] == (False, True)


def _repo(tmp_path: Path) -> Path:
    repo = (tmp_path / "repo").resolve()
    (repo / ".backlog" / "queue").mkdir(parents=True)
    (repo / ".backlog" / "parked").mkdir()
    subprocess.run(["git", "-C", str(repo), "init", "-q", "-b", "main"], check=True)  # noqa: S603, S607
    ident = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
    argv = ["git", "-C", str(repo), *ident, "commit", "-q", "--allow-empty", "-m", "x"]
    subprocess.run(argv, check=True)  # noqa: S603
    subprocess.run(["git", "-C", str(repo), "branch", "task/real"], check=True)  # noqa: S603, S607
    return repo


def _slot(branch: str) -> dict[str, str]:
    return {"branch": branch, "worktree": "/w"}


def test_isolation_guard_tickets(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    backlog = repo / ".backlog"
    (backlog / "queue" / "ghost.json").write_text(json.dumps({"branch": "task/ghost"}))
    before = snapshot(backlog)
    assert leaks(before, backlog) == []

    (backlog / "queue" / "ghost.json").write_text(json.dumps({"branch": "task/ghost", "x": 1}))
    (backlog / "parked" / "real.json").write_text(json.dumps({"branch": "task/real"}))
    (backlog / "parked" / "new.json").write_text(json.dumps({"branch": "task/none"}))
    names = sorted(p.name for p in leaks(before, backlog))
    assert names == ["ghost.json", "new.json"]


def test_isolation_guard_ignores_concurrent_landing_and_slot_changes(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    backlog = repo / ".backlog"
    (backlog / "landing.log").write_text(json.dumps({"branch": "task/real"}) + "\n")
    slots = {"1": _slot("task/real"), "2": _slot("task/real")}
    (backlog / "slots.json").write_text(json.dumps(slots))
    before = snapshot(backlog)

    # A concurrent queue run: a landing appended for a live branch, its slot removed.
    with (backlog / "landing.log").open("a") as log:
        log.write(json.dumps({"branch": "task/real", "outcome": "landed"}) + "\n")
    (backlog / "slots.json").write_text(json.dumps({"1": _slot("task/real")}))
    assert leaks(before, backlog) == []

    # `task-up` for a live branch adds a slot.
    (backlog / "slots.json").write_text(
        json.dumps({"1": _slot("task/real"), "3": _slot("task/real")})
    )
    assert leaks(before, backlog) == []


def test_isolation_guard_flags_fake_landing_and_slot(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    backlog = repo / ".backlog"
    (backlog / "landing.log").write_text(json.dumps({"branch": "task/real"}) + "\n")
    (backlog / "slots.json").write_text(json.dumps({"1": _slot("task/real")}))
    before = snapshot(backlog)

    with (backlog / "landing.log").open("a") as log:
        log.write(json.dumps({"branch": "task/ghost"}) + "\n")
    (backlog / "slots.json").write_text(json.dumps({"1": _slot("task/ghost")}))
    assert sorted(p.name for p in leaks(before, backlog)) == ["landing.log", "slots.json"]

    (backlog / "landing.log").write_text("not json\n")
    (backlog / "slots.json").write_text("not json")
    assert sorted(p.name for p in leaks(before, backlog)) == ["landing.log", "slots.json"]
