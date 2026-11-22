# 01: Write guard and secret-read guard

**Spec:** docs/specs/00c-agent-guardrails.md

**What to build:** Claude Code PreToolUse hook scripts that deny writes outside the session's worktree and reads of secrets, credential stores and `private/exports/`, driven by one deny-list config shared with their tests. Scripts and tests only — registration in `.claude/settings.json` happens in ticket 04.

**Blocked by:** None (can start immediately)

**Status:** done

- [x] One config file holds the deny lists and allowed extra write roots (scratchpad/temp)
- [x] Write guard: Write/Edit/NotebookEdit and shell redirections/obvious write commands to paths outside the git top level (resolved, symlink-free) are denied
- [x] Secret-read guard: Read/Grep/Glob and shell access to `.env*` (not `.env.example`), `~/.ssh`, `~/.aws`, `~/.config/gh`, `~/.docker/config.json`, `~/.netrc`, git credential stores, `security` keychain CLI, `private/exports/` are denied
- [x] Fail closed: an erroring hook denies with the error in its message
- [x] Tests feed each hook realistic hook-input JSON for allowed and denied cases (each rule bites, W25); part of `make check`

## Implementation notes

- Scripts: `.claude/hooks/write_guard.py`, `secret_read_guard.py`, `_common.py`; config `.claude/hooks/guard-config.json`. Run with `python3` (stdlib, 3.9+ compatible; system python3 is 3.10), so no uv or venv is needed at hook time.
- Hook input fields relied on (https://code.claude.com/docs/en/hooks, PreToolUse): `tool_name`, `cwd`, `tool_input.file_path` (Write/Edit/MultiEdit/Read), `tool_input.notebook_path` (NotebookEdit; not in the docs, accepted defensively), `tool_input.path`/`pattern`/`glob` (Grep/Glob), `tool_input.command` (Bash). Deny output: `hookSpecificOutput.permissionDecision: "deny"` with `permissionDecisionReason`, exit 0.
- Known limits: Bash checks are text patterns (no `bash -c`, scripts, `dd of=`, runtime-built paths); the sandbox in ticket 04 is the backstop. A hook that cannot start (missing python3) exits non-2 and does not block; ticket 04 should keep the sandbox on.
