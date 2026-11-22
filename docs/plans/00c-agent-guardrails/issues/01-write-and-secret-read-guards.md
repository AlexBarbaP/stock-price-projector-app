# 01: Write guard and secret-read guard

**Spec:** docs/specs/00c-agent-guardrails.md

**What to build:** Claude Code PreToolUse hook scripts that deny writes outside the session's worktree and reads of secrets, credential stores and `private/exports/`, driven by one deny-list config shared with their tests. Scripts and tests only — registration in `.claude/settings.json` happens in ticket 04.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] One config file holds the deny lists and allowed extra write roots (scratchpad/temp)
- [ ] Write guard: Write/Edit/NotebookEdit and shell redirections/obvious write commands to paths outside the git top level (resolved, symlink-free) are denied
- [ ] Secret-read guard: Read/Grep/Glob and shell access to `.env*` (not `.env.example`), `~/.ssh`, `~/.aws`, `~/.config/gh`, `~/.docker/config.json`, `~/.netrc`, git credential stores, `security` keychain CLI, `private/exports/` are denied
- [ ] Fail closed: an erroring hook denies with the error in its message
- [ ] Tests feed each hook realistic hook-input JSON for allowed and denied cases (each rule bites, W25); part of `make check`
