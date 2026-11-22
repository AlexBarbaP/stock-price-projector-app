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
