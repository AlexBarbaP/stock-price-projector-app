"""`scripts/check.sh` names the step that failed (spec 00b, W25)."""

import os
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]


def test_forced_failure_exits_non_zero_and_names_the_step() -> None:
    # CHECK_FAIL_STEP swaps the first step's command for `false`, so no real tool runs.
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["bash", str(REPO / "scripts" / "check.sh")],  # noqa: S607
        cwd=REPO,
        env={**os.environ, "CHECK_FAIL_STEP": "lint"},
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode != 0
    assert "FAIL [check] step 'lint'" in result.stderr + result.stdout
    assert "[check] typecheck" not in result.stdout  # stopped at the first failure


def test_check_root_sets_the_tree_checked_so_the_queue_can_run_mains_copy(tmp_path: Path) -> None:
    """The merge queue runs main's check.sh from a temp file against a task worktree."""
    copy = tmp_path / "check.sh"
    copy.write_text((REPO / "scripts" / "check.sh").read_text())
    missing = tmp_path / "no-such-worktree"
    result = subprocess.run(  # noqa: S603 (fixed argv, no shell)
        ["bash", str(copy)],  # noqa: S607
        cwd=tmp_path,
        env={**os.environ, "CHECK_ROOT": str(missing), "CHECK_FAIL_STEP": "lint"},
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert result.returncode != 0
    assert str(missing) in result.stderr
    assert "[check] lint" not in result.stdout  # no step ran outside the named tree
