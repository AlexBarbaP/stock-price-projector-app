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
