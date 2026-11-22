"""The single PreToolUse entry point (W22: one light process per tool call).

Registered once in .claude/settings.json for every guarded tool. Runs the write, secret-read and
git guards in one Python process, sharing the parsed payload, the config, the worktree root and
cached git queries; the first deny wins. Each guard skips tools it does not cover. Any exception,
including a git query over its 2 s timeout, denies (fail closed; see _common.decide).
Tests: backend/tests/guards/test_guard_dispatcher.py.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _common as common
import git_guard
import secret_read_guard
import write_guard

GUARDS = (
    ("write-guard", write_guard.check),
    ("secret-read-guard", secret_read_guard.check),
    ("git-guard", git_guard.check),
)

if __name__ == "__main__":
    common.run_guards(GUARDS)
