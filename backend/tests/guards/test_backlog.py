"""Backlog run state: `scripts/backlog.py` (spec 00e, ticket 02), in throwaway git repos.

Each test builds a fresh repository holding a fixture `docs/BACKLOG.md` and a plan folder in
the 00e `plan.md` format, then runs the real script with subprocess from the repository (or a
worktree of it). It checks only outcomes: exit codes, the JSON last line, `.backlog/` files.
Queue outcomes (landing log, tickets, parked files, slots) are written as the 00d tools write
them.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPT = REPO / "scripts" / "backlog.py"
SPEC = "01"
DASH, CHECK = "—", "✓"

# (id, slug, blocked by, complexity, ui, schema, lines, milestone)
Row = tuple[str, str, str, str, str, str, str, str]
TWO_MILESTONES = [("M1", "First", "100"), ("M2", "Second", "50")]
DECISION_LOG = (
    "## Decision log\n\n| Date | Task | Question | Options | Choice | Reason |\n"
    "| --- | --- | --- | --- | --- | --- |\n"
)


def row(
    tid: str,
    blocked: str = DASH,
    complexity: str = "standard",
    ui: str = "",
    schema: str = "",
    milestone: str = "M1",
    lines: str = "10",
) -> Row:
    return (tid, f"task-{tid}", blocked, complexity, ui, schema, lines, milestone)


def plan_text(
    rows: list[Row],
    milestones: list[tuple[str, str, str]] | None = None,
    approved: bool = True,
) -> str:
    milestones = milestones or [("M1", "Everything", "100")]
    out = ["# Plan: fixture", ""]
    if approved:
        out += ["Approved by the owner on 2026-11-22.", ""]
    out += ["## Milestones", "", "| Milestone | Goal | Est. lines |", "| --- | --- | --- |"]
    out += [f"| {m} | {goal} | {lines} |" for m, goal, lines in milestones]
    out += ["", "## Task graph", ""]
    out += [
        "| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for tid, slug, blocked, complexity, ui, schema, lines, milestone in rows:
        title = f"Task {tid} (`x`)"
        out.append(
            f"| {tid} | {slug} | {title} | {blocked} | {complexity} | {ui} | {schema} "
            f"| {lines} | {milestone} |"
        )
    out += ["", "Table rules: prose after the table.", "", DECISION_LOG]
    return "\n".join(out) + "\n"


def backlog_text(statuses: dict[str, str]) -> str:
    out = [
        "# Backlog",
        "",
        "| Order | Design spec | Status |",
        "| --- | --- | --- |",
        "| D-1 | [D00 Design](specs/D00.md) | approved |",
        "",
        "| Order | Spec | Covers | Status | Readiness |",
        "| --- | --- | --- | --- | --- |",
    ]
    for spec, status in statuses.items():
        out.append(f"| 1 | [{spec} Some spec](specs/{spec}-x.md) | A1 | {status} | — |")
    return "\n".join(out) + "\n"


FOUNDATION_DONE = {s: "done" for s in ("00a", "00b", "00c", "00d", "00e")}


def git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> str:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["git", "-C", str(cwd), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
        env={**os.environ, **(env or {})},
    )
    return result.stdout.strip()


def write_plan(root: Path, text: str, spec: str = SPEC) -> Path:
    path = root / "docs" / "plans" / f"{spec}-fixture" / "plan.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = (tmp_path / "main-repo").resolve()
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "t@example.com")
    git(root, "config", "user.name", "t")
    git(root, "config", "commit.gpgsign", "false")
    (root / "docs").mkdir()
    (root / "docs" / "BACKLOG.md").write_text(backlog_text({**FOUNDATION_DONE, SPEC: "planned"}))
    write_plan(root, plan_text([row("01"), row("02", blocked="01")]))
    git(root, "add", ".")
    git(root, "commit", "-q", "-m", "seed")
    return root


def run(cwd: Path, *args: str) -> tuple[int, dict[str, Any]]:
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        [sys.executable, str(SCRIPT), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    lines = result.stdout.strip().splitlines()
    assert lines, f"no stdout; stderr: {result.stderr}"
    return result.returncode, json.loads(lines[-1])


def ok(cwd: Path, *args: str) -> dict[str, Any]:
    code, data = run(cwd, *args)
    assert code == 0, data
    return data


def state(root: Path, spec: str = SPEC) -> dict[str, Any]:
    return json.loads((root / ".backlog" / spec / "state.json").read_text())


def set_plan(root: Path, rows: list[Row], **kwargs: Any) -> None:
    write_plan(root, plan_text(rows, **kwargs))


def iso(minutes_ago: float = 0) -> str:
    when = datetime.now(UTC) - timedelta(minutes=minutes_ago)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


def branch(tid: str, slug: str | None = None) -> str:
    return f"task/{SPEC}-{tid}-{slug or f'task-{tid}'}"


def log_landing(
    root: Path,
    tid: str,
    old: str = "",
    new: str = "",
    minutes_ago: float = 5,
    slug: str | None = None,
) -> None:
    entry: dict[str, Any] = {
        "time": iso(minutes_ago), "task_id": f"{SPEC}-{tid}", "branch": branch(tid, slug),
        "outcome": "landed", "old_main": old, "new_main": new, "commits": [], "gate": "pass",
    }  # fmt: skip
    path = root / ".backlog" / "landing.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        handle.write(json.dumps(entry) + "\n")


def land(root: Path, *tids: str) -> None:
    """Record landings in the log, then let `sync` pick them up."""
    for tid in tids:
        log_landing(root, tid)
    ok(root, "sync", SPEC)


def ids(items: list[dict[str, Any]]) -> list[str]:
    return [item["id"] for item in items]


# --- plan parsing ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rows", "milestones", "needle"),
    [
        ([row("1")], None, "ID"),
        ([("01", "Bad_Slug", DASH, "standard", "", "", "1", "M1")], None, "slug"),
        ([row("01", complexity="hard")], None, "complexity"),
        ([row("01", ui="yes")], None, "UI"),
        ([row("01", schema="x")], None, "Schema"),
        ([row("01", lines="many")], None, "Lines"),
        ([row("01", milestone="M9")], None, "milestone"),
        ([row("01", blocked="07")], None, "unknown blocker"),
        ([row("01", blocked="1,")], None, "Blocked by"),
        ([row("01"), row("01")], None, "duplicate"),
        ([row("01", blocked="02"), row("02", blocked="01")], None, "cycle"),
        ([row("01")], [("M1", "x", "lots")], "Est. lines"),
        ([row("01")], [("M1", "x", "1"), ("M1", "y", "2")], "duplicate milestone"),
        ([row("00")], None, "reserved"),
        ([row("99")], None, "reserved"),
        (
            [row("01", milestone="M2"), row("02", blocked="01")],
            TWO_MILESTONES,
            "later milestone",
        ),
    ],
)
def test_init_rejects_a_bad_plan(
    repo: Path, rows: list[Row], milestones: list[tuple[str, str, str]] | None, needle: str
) -> None:
    set_plan(repo, rows, milestones=milestones)
    code, data = run(repo, "init", SPEC)
    assert code == 2
    assert needle.lower() in data["error"].lower()
    assert not (repo / ".backlog" / SPEC / "state.json").exists()


def test_init_rejects_a_changed_table_header(repo: Path) -> None:
    path = write_plan(repo, plan_text([row("01")]).replace("| Complexity |", "| Size |"))
    code, data = run(repo, "init", SPEC)
    assert code == 2
    assert "Task graph" in data["error"]
    assert path.name in data["error"]


@pytest.mark.parametrize(
    ("log", "needle"),
    [("", "Decision log"), ("## Decision log\n\nNo table yet.\n", "no table")],
)
def test_init_rejects_a_plan_without_the_decision_log_table(
    repo: Path, log: str, needle: str
) -> None:
    write_plan(repo, plan_text([row("01")]).replace(DECISION_LOG, log))
    code, data = run(repo, "init", SPEC)
    assert code == 2
    assert needle in data["error"]


def test_a_plan_row_with_a_run_time_task_id_but_another_slug_is_a_duplicate(
    repo: Path, tmp_path: Path
) -> None:
    ok(repo, "init", SPEC)
    ticket = tmp_path / "t.md"
    ticket.write_text("x\n")
    ok(repo, "add-task", SPEC, "--slug", "fix", "--title", "Fix", "--milestone", "M1",
       "--ticket", str(ticket))  # fmt: skip
    # The closing task copied it: same ID and slug is the same task, not a duplicate.
    rows = [row("01"), row("02", blocked="01"), ("03", "fix", DASH, "standard", "", "", "0", "M1")]
    set_plan(repo, rows)
    assert ids(ok(repo, "next", SPEC)["start"]) == ["01", "03"]
    set_plan(repo, [row("01"), row("02", blocked="01"), row("03")])
    code, data = run(repo, "next", SPEC)
    assert code == 2
    assert "duplicate task ID 03" in data["error"]


@pytest.mark.parametrize(("spec", "needle"), [("1x", "spec"), ("02", "no plan")])
def test_bad_spec_or_missing_plan_is_an_input_error(repo: Path, spec: str, needle: str) -> None:
    code, data = run(repo, "init", spec)
    assert code == 2
    assert needle in data["error"]


def test_the_real_00e_plan_parses(tmp_path: Path) -> None:
    """The plan format is fixed by the 00e plan.md itself."""
    root = (tmp_path / "r").resolve()
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    source = REPO / "docs" / "plans" / "00e-project-skills-orchestration" / "plan.md"
    write_plan(root, source.read_text(), spec="00e")
    data = ok(root, "init", "00e")
    assert sorted(data["tasks"]) == [f"{n:02d}" for n in range(1, 16)]
    assert data["milestones"] == ["M1", "cleanup"]


# --- approved --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("spec", "statuses", "approved", "reasons"),
    [
        ("01", {**FOUNDATION_DONE, "01": "planned"}, True, []),
        ("01", {**FOUNDATION_DONE, "01": "building"}, True, []),
        ("01", {**FOUNDATION_DONE, "01": "approved"}, True, ["'approved'"]),
        ("01", {**FOUNDATION_DONE}, True, ["no row"]),
        ("01", {**FOUNDATION_DONE, "01": "planned"}, False, ["Approved by the owner"]),
        ("01", {**FOUNDATION_DONE, "00e": "building", "01": "planned"}, True, ["00e"]),
        (
            "01",
            {**FOUNDATION_DONE, "00d": "planned", "00e": "draft", "01": "grilled"},
            False,
            ["'grilled'", "Approved by the owner", "00d", "00e"],
        ),
        ("00e", {**FOUNDATION_DONE, "00d": "building", "00e": "building"}, True, []),
    ],
)
def test_approved(
    repo: Path, spec: str, statuses: dict[str, str], approved: bool, reasons: list[str]
) -> None:
    (repo / "docs" / "BACKLOG.md").write_text(backlog_text(statuses))
    write_plan(repo, plan_text([row("01")], approved=approved), spec=spec)
    code, data = run(repo, "approved", spec)
    assert code == (1 if reasons else 0)
    assert data["approved"] is (not reasons)
    assert len(data["reasons"]) == len(reasons)
    for needle, reason in zip(reasons, data["reasons"], strict=True):
        assert needle in reason


# --- init and resume -------------------------------------------------------------------------


def test_init_creates_every_task_pending(repo: Path) -> None:
    data = ok(repo, "init", SPEC)
    assert data["created"] is True
    assert data["tasks"] == {"01": "pending", "02": "pending"}
    saved = state(repo)
    assert saved["spec"] == SPEC
    assert saved["extra_tasks"] == []
    assert saved["gates"] == []
    assert saved["tasks"]["01"]["state"] == "pending"
    assert set(saved["tasks"]["01"]) == {
        "state", "slot", "model", "started", "last_activity", "agent", "review_round", "note",
    }  # fmt: skip


def test_resume_after_a_stop_keeps_states_and_adds_new_plan_tasks(repo: Path) -> None:
    ok(repo, "init", SPEC)
    ok(repo, "mark", SPEC, "01", "implementing", "--slot", "1", "--agent", "a1")
    # The run stops here (Mac asleep); the plan gained a task meanwhile.
    set_plan(repo, [row("01"), row("02", blocked="01"), row("03")])
    data = ok(repo, "init", SPEC)
    assert data["created"] is False
    assert data["added"] == ["03"]
    assert data["tasks"] == {"01": "implementing", "02": "pending", "03": "pending"}
    assert state(repo)["tasks"]["01"]["agent"] == "a1"
    assert ids(ok(repo, "next", SPEC)["start"]) == ["03"]


# --- next ------------------------------------------------------------------------------------


def test_next_offers_only_tasks_whose_blockers_landed(repo: Path) -> None:
    set_plan(repo, [row("01"), row("02", blocked="01"), row("03", blocked="01,02"), row("04")])
    ok(repo, "init", SPEC)
    first = ok(repo, "next", SPEC)
    assert ids(first["start"]) == ["01", "04"]
    assert first["start"][0] == {
        "id": "01", "task": f"{SPEC}-01-task-01", "slot": 1, "model": "sonnet",
        "ui": False, "schema": False,
    }  # fmt: skip
    assert first["start"][1]["slot"] == 2
    land(repo, "01")
    assert ids(ok(repo, "next", SPEC)["start"]) == ["02", "04"]
    land(repo, "02")
    assert ids(ok(repo, "next", SPEC)["start"]) == ["03", "04"]


def test_next_does_not_change_state(repo: Path) -> None:
    ok(repo, "init", SPEC)
    before = state(repo)
    ok(repo, "next", SPEC)
    assert state(repo) == before


@pytest.mark.parametrize(
    ("rows", "in_flight", "expected"),
    [
        # at most 3 in flight
        ([row("01"), row("02"), row("03"), row("04")], [], ["01", "02", "03"]),
        ([row("01"), row("02"), row("03"), row("04")], ["01", "02"], ["03"]),
        # at most 1 ui in flight
        ([row("01", ui=CHECK), row("02", ui=CHECK), row("03")], [], ["01", "03"]),
        ([row("01", ui=CHECK), row("02", ui=CHECK), row("03")], ["01"], ["03"]),
        # at most 1 schema in flight
        ([row("01", schema=CHECK), row("02", schema=CHECK), row("03")], [], ["01", "03"]),
        ([row("01", schema=CHECK), row("02", schema=CHECK)], ["01"], []),
        # one task may be both
        (
            [row("01", ui=CHECK, schema=CHECK), row("02", ui=CHECK), row("03", schema=CHECK)],
            [],
            ["01"],
        ),
    ],
)
def test_next_respects_the_w9_limits(
    repo: Path, rows: list[Row], in_flight: list[str], expected: list[str]
) -> None:
    set_plan(repo, rows)
    ok(repo, "init", SPEC)
    for slot, tid in enumerate(in_flight, start=1):
        ok(repo, "mark", SPEC, tid, "reviewing", "--slot", str(slot))
    assert ids(ok(repo, "next", SPEC)["start"]) == expected


def test_next_uses_only_free_slots(repo: Path) -> None:
    set_plan(repo, [row("01"), row("02"), row("03")])
    ok(repo, "init", SPEC)
    # A parked worktree of another spec still holds slot 2.
    slots = {"2": {"task_id": "00x-05", "worktree": "/nowhere"}}
    (repo / ".backlog" / "slots.json").write_text(json.dumps(slots))
    start = ok(repo, "next", SPEC)["start"]
    assert [(i["id"], i["slot"]) for i in start] == [("01", 1), ("02", 3)]


def test_next_picks_opus_for_complex_tasks(repo: Path) -> None:
    set_plan(repo, [row("01", complexity="complex"), row("02")])
    ok(repo, "init", SPEC)
    models = {i["id"]: i["model"] for i in ok(repo, "next", SPEC)["start"]}
    assert models == {"01": "opus", "02": "sonnet"}


@pytest.mark.parametrize("blocker_state", ["parked", "hard-stop", "abandoned"])
def test_next_holds_dependents_of_a_stuck_task(repo: Path, blocker_state: str) -> None:
    set_plan(repo, [row("01"), row("02", blocked="01"), row("03", blocked="02"), row("04")])
    ok(repo, "init", SPEC)
    ok(repo, "mark", SPEC, "01", blocker_state, "--slot", "1")
    data = ok(repo, "next", SPEC)
    assert ids(data["start"]) == ["04"]
    assert data["held"] == [
        {"id": "02", "task": f"{SPEC}-02-task-02", "held_by": ["01"]},
        {"id": "03", "task": f"{SPEC}-03-task-03", "held_by": ["01"]},
    ]
    land(repo, "04")
    # Behind a parked or abandoned task 02 and 03 can never start: settled. A hard stop can be
    # answered, so its dependents keep the milestone open.
    settled = blocker_state != "hard-stop"
    milestone = ok(repo, "milestone", SPEC)
    assert milestone["all_terminal"] is settled
    assert milestone["held"] == [{"id": "02", "held_by": ["01"]}, {"id": "03", "held_by": ["01"]}]
    assert ok(repo, "next", SPEC)["all_terminal"] is settled


def test_next_waits_for_the_earliest_open_milestone(repo: Path) -> None:
    set_plan(repo, [row("01"), row("02", milestone="M2")], milestones=TWO_MILESTONES)
    ok(repo, "init", SPEC)
    assert ids(ok(repo, "next", SPEC)["start"]) == ["01"]
    land(repo, "01")
    data = ok(repo, "next", SPEC)
    assert data["start"] == []
    assert data["milestone"] == "M1"
    assert data["gate_due"] is True
    head = git(repo, "rev-parse", "HEAD")
    ok(repo, "gate-result", SPEC, "--milestone", "M1", "--sha", head, "--pass")
    data = ok(repo, "next", SPEC)
    assert data["milestone"] == "M2"
    assert ids(data["start"]) == ["02"]


def test_next_without_state_asks_for_init(repo: Path) -> None:
    code, data = run(repo, "next", SPEC)
    assert code == 2
    assert "init" in data["error"]


# --- mark, activity, stale -------------------------------------------------------------------


def test_mark_records_a_transition(repo: Path) -> None:
    set_plan(repo, [row("01", complexity="complex")])
    ok(repo, "init", SPEC)
    data = ok(repo, "mark", SPEC, "01", "implementing", "--slot", "2", "--agent", "ag-1",
              "--note", "go")  # fmt: skip
    assert (data["from"], data["to"]) == ("pending", "implementing")
    task = state(repo)["tasks"]["01"]
    assert task["state"] == "implementing"
    assert (task["slot"], task["agent"], task["note"], task["model"]) == (2, "ag-1", "go", "opus")
    assert task["started"] and task["last_activity"]
    started = task["started"]
    ok(repo, "mark", SPEC, "01", "reviewing")
    ok(repo, "mark", SPEC, "01", "implementing")
    ok(repo, "mark", SPEC, "01", "reviewing")
    task = state(repo)["tasks"]["01"]
    assert task["started"] == started
    assert task["review_round"] == 2
    assert task["slot"] == 2


@pytest.mark.parametrize(
    ("args", "needle"),
    [
        (["01", "flying"], "state"),
        (["07", "implementing"], "task"),
        (["01", "implementing", "--slot", "4"], "slot"),
        (["01", "implementing"], "--slot"),
    ],
)
def test_mark_rejects_bad_input(repo: Path, args: list[str], needle: str) -> None:
    ok(repo, "init", SPEC)
    code, data = run(repo, "mark", SPEC, *args)
    assert code == 2
    assert needle in data["error"]
    assert state(repo)["tasks"]["01"]["state"] == "pending"


def test_a_pending_task_can_take_a_hard_stop_without_a_slot(repo: Path) -> None:
    set_plan(repo, [row("01"), row("02"), row("03"), row("04")])
    ok(repo, "init", SPEC)
    data = ok(repo, "mark", SPEC, "04", "hard-stop", "--note", "needs a host")
    assert (data["from"], data["to"]) == ("pending", "hard-stop")
    assert state(repo)["tasks"]["04"]["slot"] is None
    # Without a slot it holds no place in flight: three tasks may still start.
    assert ids(ok(repo, "next", SPEC)["start"]) == ["01", "02", "03"]


def backdate(root: Path, tid: str, minutes: float) -> None:
    path = root / ".backlog" / SPEC / "state.json"
    data = json.loads(path.read_text())
    data["tasks"][tid]["last_activity"] = iso(minutes)
    path.write_text(json.dumps(data))


def test_stale_lists_silent_in_flight_tasks(repo: Path) -> None:
    set_plan(repo, [row("01"), row("02"), row("03"), row("04")])
    ok(repo, "init", SPEC)
    for tid in ("01", "02", "03"):
        ok(repo, "mark", SPEC, tid, "implementing", "--slot", "1")
        backdate(repo, tid, 90)
    backdate(repo, "04", 500)  # pending: never stale
    # 02 committed recently on its task branch: that counts as activity.
    git(repo, "branch", f"task/{SPEC}-02-task-02")
    git(repo, "switch", "-q", f"task/{SPEC}-02-task-02")
    (repo / "work.txt").write_text("x\n")
    git(repo, "add", "work.txt")
    git(repo, "commit", "-q", "-m", "work")
    git(repo, "switch", "-q", "main")
    # 03 called `activity`.
    ok(repo, "activity", SPEC, "03")
    data = ok(repo, "stale", SPEC)
    assert ids(data["stale"]) == ["01"]
    assert data["stale"][0]["silent_minutes"] >= 89
    assert ids(ok(repo, "stale", SPEC, "--minutes", "200")["stale"]) == []


def test_old_branch_commits_do_not_hide_silence(repo: Path) -> None:
    ok(repo, "init", SPEC)
    ok(repo, "mark", SPEC, "01", "implementing", "--slot", "1")
    backdate(repo, "01", 120)
    git(repo, "branch", f"task/{SPEC}-01-task-01")
    git(repo, "switch", "-q", f"task/{SPEC}-01-task-01")
    (repo / "work.txt").write_text("x\n")
    git(repo, "add", "work.txt")
    old = iso(100)
    git(repo, "commit", "-q", "-m", "w", env={"GIT_COMMITTER_DATE": old, "GIT_AUTHOR_DATE": old})
    git(repo, "switch", "-q", "main")
    assert ids(ok(repo, "stale", SPEC)["stale"]) == ["01"]


# --- sync ------------------------------------------------------------------------------------


def test_sync_maps_queue_outcomes_to_states(repo: Path) -> None:
    set_plan(repo, [row(t) for t in ("01", "02", "03", "04", "05", "06")])
    ok(repo, "init", SPEC)
    for tid in ("01", "02", "03", "04", "05"):
        ok(repo, "mark", SPEC, tid, "ready", "--slot", "1")
    ok(repo, "mark", SPEC, "06", "abandoned")
    backlog = repo / ".backlog"
    log_landing(repo, "01")
    log_landing(repo, "06")  # abandoned stays abandoned
    queue = backlog / "queue"
    queue.mkdir(parents=True)
    base = {"spec_id": SPEC, "branch": "b", "worktree_path": "/w", "head_sha": "0" * 40,
            "timestamp": iso()}  # fmt: skip
    tickets = {
        "02": {"ready": False, "attempt_count": 1, "failure": {"kind": "gate"}},
        "03": {"ready": False, "attempt_count": 1},  # repair commit: hook dropped `failure`
        "04": {"ready": True, "attempt_count": 0},  # waiting in the queue: unchanged
    }
    for tid, fields in tickets.items():
        ticket = {**base, "task_id": f"{SPEC}-{tid}", **fields}
        (queue / f"{SPEC}-{tid}.json").write_text(json.dumps(ticket))
    (backlog / "parked").mkdir()
    parked = {"task_id": f"{SPEC}-05", "branch": branch("05")}
    (backlog / "parked" / f"{SPEC}-05.json").write_text(json.dumps(parked))
    # Another spec's outcomes are ignored.
    (queue / "02-01.json").write_text(json.dumps({"task_id": "02-01", "ready": False,
                                                  "attempt_count": 2}))  # fmt: skip
    changes = ok(repo, "sync", SPEC)["changes"]
    assert changes == [
        {"id": "01", "from": "ready", "to": "landed"},
        {"id": "02", "from": "ready", "to": "needs-repair"},
        {"id": "05", "from": "ready", "to": "parked"},
    ]
    states = {tid: t["state"] for tid, t in state(repo)["tasks"].items()}
    assert states == {"01": "landed", "02": "needs-repair", "03": "ready", "04": "ready",
                      "05": "parked", "06": "abandoned"}  # fmt: skip
    assert ok(repo, "sync", SPEC)["changes"] == []


def test_sync_ignores_outcomes_of_another_branch_with_the_same_task_id(repo: Path) -> None:
    ok(repo, "init", SPEC)
    # A stray parked ticket and a landing of an older branch `task/01-01-d` (e.g. a test leak).
    parked = repo / ".backlog" / "parked"
    parked.mkdir(parents=True)
    stray = {"task_id": f"{SPEC}-01", "branch": branch("01", "d"), "failure": {"kind": "x"}}
    (parked / f"{SPEC}-01.json").write_text(json.dumps(stray))
    log_landing(repo, "02", slug="other")
    assert ok(repo, "sync", SPEC)["changes"] == []
    assert ids(ok(repo, "next", SPEC)["start"]) == ["01"]
    milestone = ok(repo, "milestone", SPEC)
    assert milestone["last_landing"] is None
    assert milestone["range"] is None
    # The plan task's own outcomes still count.
    (parked / f"{SPEC}-01.json").write_text(json.dumps({**stray, "branch": branch("01")}))
    assert ok(repo, "sync", SPEC)["changes"] == [{"id": "01", "from": "pending", "to": "parked"}]


# --- add-task --------------------------------------------------------------------------------


def test_add_task_appends_a_run_time_task(repo: Path, tmp_path: Path) -> None:
    ok(repo, "init", SPEC)
    ticket = tmp_path / "fix.md"
    ticket.write_text("# Fix the gate\n")
    data = ok(repo, "add-task", SPEC, "--slug", "fix-gate", "--title", "Fix the gate",
              "--milestone", "M1", "--blocked-by", "01", "--complexity", "complex", "--ui",
              "--lines", "30", "--ticket", str(ticket))  # fmt: skip
    assert data["id"] == "03"
    assert data["task"] == f"{SPEC}-03-fix-gate"
    saved = state(repo)
    assert saved["tasks"]["03"]["state"] == "pending"
    assert saved["extra_tasks"] == [{
        "id": "03", "slug": "fix-gate", "title": "Fix the gate", "blocked_by": ["01"],
        "complexity": "complex", "ui": True, "schema": False, "lines": 30, "milestone": "M1",
    }]  # fmt: skip
    copied = repo / ".backlog" / SPEC / "tasks" / "03-fix-gate.md"
    assert copied.read_text() == "# Fix the gate\n"
    data = ok(repo, "add-task", SPEC, "--slug", "cleanup", "--title", "Cleanup",
              "--milestone", "cleanup", "--new-milestone", "--ticket", str(ticket))  # fmt: skip
    assert data["id"] == "04"
    land(repo, "01")
    start = ok(repo, "next", SPEC)["start"]
    assert [(i["id"], i["model"], i["ui"]) for i in start] == [("02", "sonnet", False),
                                                                ("03", "opus", True)]  # fmt: skip


def test_add_task_never_takes_id_99(repo: Path, tmp_path: Path) -> None:
    set_plan(repo, [row("01"), row("98")])
    ok(repo, "init", SPEC)
    ticket = tmp_path / "t.md"
    ticket.write_text("x\n")
    code, data = run(repo, "add-task", SPEC, "--slug", "s", "--title", "T", "--milestone", "M1",
                     "--ticket", str(ticket))  # fmt: skip
    assert code == 2
    assert "99" in data["error"]


@pytest.mark.parametrize(
    ("extra", "needle"),
    [
        (["--blocked-by", "42"], "unknown blocker"),
        (["--complexity", "huge"], "complexity"),
        (["--slug", "Bad Slug"], "slug"),
        (["--milestone", "cleanup"], "--new-milestone"),
        (["--lines", "-5"], "negative"),
        (["--blocked-by", "02"], "later milestone"),
    ],
)
def test_add_task_rejects_bad_input(
    repo: Path, tmp_path: Path, extra: list[str], needle: str
) -> None:
    set_plan(repo, [row("01"), row("02", milestone="M2")], milestones=TWO_MILESTONES)
    ok(repo, "init", SPEC)
    ticket = tmp_path / "t.md"
    ticket.write_text("x\n")
    args = ["--slug", "s", "--title", "T", "--milestone", "M1", "--ticket", str(ticket)]
    code, data = run(repo, "add-task", SPEC, *args, *extra)
    assert code == 2
    assert needle in data["error"]
    assert state(repo)["extra_tasks"] == []


# --- milestone and gate-result ---------------------------------------------------------------


def commit_files(root: Path, files: dict[str, int]) -> tuple[str, str]:
    old = git(root, "rev-parse", "HEAD")
    for path, count in files.items():
        target = root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("".join(f"line {n}\n" for n in range(count)))
        git(root, "add", path)
    git(root, "commit", "-q", "-m", "task")
    return old, git(root, "rev-parse", "HEAD")


def test_mark_refuses_to_move_a_landed_task(repo: Path) -> None:
    ok(repo, "init", SPEC)
    land(repo, "01")
    code, data = run(repo, "mark", SPEC, "01", "hard-stop", "--note", "flaky gate")
    assert code == 2
    assert "landed" in data["error"]
    assert state(repo)["tasks"]["01"]["state"] == "landed"


def test_milestone_range_ignores_fix_forward_landing_after_a_later_milestone_started(
    repo: Path,
) -> None:
    set_plan(repo, [row("01"), row("02", milestone="M2")], milestones=TWO_MILESTONES)
    ok(repo, "init", SPEC)
    old1, new1 = commit_files(repo, {"scripts/a.py": 1})
    log_landing(repo, "01", old1, new1, minutes_ago=30)
    old2, new2 = commit_files(repo, {"scripts/b.py": 1})
    log_landing(repo, "02", old2, new2, minutes_ago=20)
    ticket = repo / "fix.md"
    ticket.write_text("fix\n")
    fix = ok(repo, "add-task", SPEC, "--slug", "fix", "--title", "Fix", "--milestone", "M1",
             "--ticket", str(ticket))["id"]  # fmt: skip
    old3, new3 = commit_files(repo, {"scripts/c.py": 1})
    log_landing(repo, fix, old3, new3, minutes_ago=10, slug="fix")
    ok(repo, "sync", SPEC)
    assert ok(repo, "milestone", SPEC, "--milestone", "M1")["range"] == {"from": old1, "to": new1}
    assert ok(repo, "milestone", SPEC, "--milestone", "M2")["range"] == {"from": old2, "to": new2}


def test_milestone_counts_actual_lines_without_tests_generated_code_and_docs(repo: Path) -> None:
    ok(repo, "init", SPEC)
    old, new = commit_files(repo, {
        "backend/src/app/x.py": 7,
        "backend/tests/test_x.py": 50,
        "frontend/e2e/flow.spec.ts": 50,
        "frontend/src/a.test.tsx": 50,
        "frontend/src/api/generated/client.ts": 50,
        "openapi.json": 50,
        "docs/manual/page.md": 50,
        "frontend/src/a.tsx": 3,
    })  # fmt: skip
    log_landing(repo, "01", old, new, minutes_ago=10)
    old2, new2 = commit_files(repo, {"scripts/tool.py": 5})
    log_landing(repo, "02", old2, new2)
    ok(repo, "sync", SPEC)
    data = ok(repo, "milestone", SPEC)
    assert data["milestone"] == "M1"
    assert data["actual_lines"] == 15
    assert data["est_lines"] == 100
    assert data["task_lines"] == 20
    assert data["tasks"] == [
        {"id": "01", "task": f"{SPEC}-01-task-01", "state": "landed"},
        {"id": "02", "task": f"{SPEC}-02-task-02", "state": "landed"},
    ]
    assert data["all_terminal"] is True
    assert data["closed"] is False
    assert data["range"] == {"from": old, "to": new2}


def test_milestone_closes_on_a_gate_record_after_the_last_landing(repo: Path) -> None:
    set_plan(repo, [row("01"), row("02"), row("03", milestone="M2")], milestones=TWO_MILESTONES)
    ok(repo, "init", SPEC)
    head = git(repo, "rev-parse", "HEAD")
    land(repo, "01")
    ok(repo, "mark", SPEC, "02", "parked")
    ok(repo, "gate-result", SPEC, "--milestone", "M1", "--sha", head, "--fail",
       "--report", "gate-report.md")  # fmt: skip
    failed = ok(repo, "milestone", SPEC)
    assert (failed["milestone"], failed["closed"]) == ("M1", False)
    assert failed["gates"][-1]["result"] == "fail"
    assert failed["gates"][-1]["report"] == "gate-report.md"
    # Fix-forward task in the same milestone; once it lands a new record closes M1.
    ticket = repo / "fix.md"
    ticket.write_text("fix\n")
    fix = ok(repo, "add-task", SPEC, "--slug", "fix", "--title", "Fix", "--milestone", "M1",
             "--ticket", str(ticket))["id"]  # fmt: skip
    assert ok(repo, "milestone", SPEC)["all_terminal"] is False
    log_landing(repo, fix, minutes_ago=0, slug="fix")
    ok(repo, "sync", SPEC)
    assert ok(repo, "milestone", SPEC)["closed"] is False
    ok(repo, "gate-result", SPEC, "--milestone", "M1", "--sha", head, "--pass")
    assert ok(repo, "milestone", SPEC, "--milestone", "M1")["closed"] is True
    assert ok(repo, "milestone", SPEC)["milestone"] == "M2"


def test_a_gate_record_before_the_last_landing_does_not_close(repo: Path) -> None:
    ok(repo, "init", SPEC)
    head = git(repo, "rev-parse", "HEAD")
    land(repo, "01")
    path = repo / ".backlog" / SPEC / "state.json"
    data = json.loads(path.read_text())
    data["gates"].append({"milestone": "M1", "sha": head, "result": "pass", "time": iso(60),
                          "report": None})  # fmt: skip
    path.write_text(json.dumps(data))
    log_landing(repo, "02", minutes_ago=1)
    ok(repo, "sync", SPEC)
    assert ok(repo, "milestone", SPEC)["closed"] is False


@pytest.mark.parametrize(
    ("args", "needle"),
    [
        (["--milestone", "M7", "--sha", "abc1234", "--pass"], "milestone"),
        (["--milestone", "M1", "--sha", "nope", "--pass"], "sha"),
    ],
)
def test_gate_result_rejects_bad_input(repo: Path, args: list[str], needle: str) -> None:
    ok(repo, "init", SPEC)
    code, data = run(repo, "gate-result", SPEC, *args)
    assert code == 2
    assert needle in data["error"]


# --- checkouts and locking -------------------------------------------------------------------


def test_a_worktree_reads_its_own_plan_and_writes_state_in_the_main_checkout(repo: Path) -> None:
    worktree = repo / ".worktrees" / f"{SPEC}-02"
    git(repo, "worktree", "add", "-q", "-b", "task/x", str(worktree), "main")
    set_plan(worktree, [row("01"), row("02", blocked="01"), row("03")])
    data = ok(worktree, "init", SPEC)
    assert sorted(data["tasks"]) == ["01", "02", "03"]
    assert (repo / ".backlog" / SPEC / "state.json").exists()
    assert not (worktree / ".backlog").exists()
    ok(worktree, "mark", SPEC, "03", "implementing", "--slot", "1")
    assert state(repo)["tasks"]["03"]["state"] == "implementing"


def test_concurrent_writes_are_not_lost(repo: Path) -> None:
    tids = [f"{n:02d}" for n in range(1, 9)]
    set_plan(repo, [row(t) for t in tids])
    ok(repo, "init", SPEC)
    procs = [
        subprocess.Popen(  # noqa: S603 (fixed argv, no shell)
            [sys.executable, str(SCRIPT), "mark", SPEC, tid, "implementing", "--slot", "1"],
            cwd=repo,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for tid in tids
    ]
    assert [p.wait(timeout=60) for p in procs] == [0] * len(tids)
    assert {t["state"] for t in state(repo)["tasks"].values()} == {"implementing"}
    leftovers = [p.name for p in (repo / ".backlog" / SPEC).iterdir() if ".tmp" in p.name]
    assert leftovers == []


def test_a_parked_task_settles_its_held_dependents_and_the_milestone_closes(repo: Path) -> None:
    set_plan(
        repo,
        [row("01"), row("02", blocked="01"), row("03", milestone="M2"), row("04")],
        milestones=TWO_MILESTONES,
    )
    ok(repo, "init", SPEC)
    ok(repo, "mark", SPEC, "01", "parked", "--slot", "1")
    land(repo, "04")
    assert ok(repo, "next", SPEC)["gate_due"] is True
    head = git(repo, "rev-parse", "HEAD")
    ok(repo, "gate-result", SPEC, "--milestone", "M1", "--sha", head, "--pass")
    assert ok(repo, "milestone", SPEC, "--milestone", "M1")["closed"] is True
    data = ok(repo, "next", SPEC)
    assert data["milestone"] == "M2"
    assert ids(data["start"]) == ["03"]
    assert ids(data["held"]) == ["02"]


def write_ticket(root: Path, tid: str, **fields: Any) -> None:
    queue = root / ".backlog" / "queue"
    queue.mkdir(parents=True, exist_ok=True)
    ticket = {"task_id": f"{SPEC}-{tid}", "spec_id": SPEC, "branch": "b", "worktree_path": "/w",
              "head_sha": "0" * 40, "timestamp": iso(), **fields}  # fmt: skip
    (queue / f"{SPEC}-{tid}.json").write_text(json.dumps(ticket))


def test_sync_never_pushes_a_repair_round_back(repo: Path) -> None:
    ok(repo, "init", SPEC)
    ok(repo, "mark", SPEC, "01", "ready", "--slot", "1")
    write_ticket(repo, "01", ready=False, attempt_count=1, failure={"kind": "gate"})
    assert ok(repo, "sync", SPEC)["changes"] == [
        {"id": "01", "from": "ready", "to": "needs-repair"}
    ]
    # The orchestrator starts the repair; the failed ticket is still there.
    ok(repo, "mark", SPEC, "01", "implementing")
    assert ok(repo, "sync", SPEC)["changes"] == []
    # The repair commit rewrites the ticket: `failure` dropped, `attempt_count` kept.
    write_ticket(repo, "01", ready=False, attempt_count=1)
    ok(repo, "mark", SPEC, "01", "committed")
    assert ok(repo, "sync", SPEC)["changes"] == []
    assert state(repo)["tasks"]["01"]["state"] == "committed"


@pytest.mark.parametrize(
    ("task_state", "agent", "is_stale"),
    [
        ("implementing", None, True),
        ("reviewing", None, True),
        ("documenting", None, True),
        ("committed", None, False),
        ("ready", None, False),
        ("hard-stop", None, False),
        ("needs-repair", None, False),
        ("needs-repair", "repairer", True),
    ],
)
def test_stale_counts_only_states_with_a_running_agent(
    repo: Path, task_state: str, agent: str | None, is_stale: bool
) -> None:
    ok(repo, "init", SPEC)
    extra = ["--agent", agent] if agent else []
    ok(repo, "mark", SPEC, "01", task_state, "--slot", "1", *extra)
    backdate(repo, "01", 90)
    assert ids(ok(repo, "stale", SPEC)["stale"]) == (["01"] if is_stale else [])
