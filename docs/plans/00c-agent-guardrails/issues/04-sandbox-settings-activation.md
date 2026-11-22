# 04: Sandbox, settings and activation

**Spec:** docs/specs/00c-agent-guardrails.md (Grill Decision 7)

**What to build:** The committed `.claude/settings.json` turns on the sandbox (writes limited to the worktree, network allowlist), registers the hooks from 01–02, and denies editing settings and hooks — and the normal dev loop (`make check`, uv, pnpm, Docker) still works inside it.

**Blocked by:** 02, 03

**Status:** ready-for-agent

- [ ] Sandbox on; network allowlist per the agentic workflow PRD Parameters table (PyPI, npm, Docker Hub/GHCR, GitHub read, Anthropic API, Yahoo Finance)
- [ ] Hooks registered (PreToolUse write, secret-read, git guards); permission denies for `git push`, editing `.claude/settings.json` and the hook scripts
- [ ] `make check` passes inside a sandboxed session (caches, Docker socket and testcontainers allowed as needed, documented)
- [ ] ADRs: agent guardrails and what they deny; network allowlist. Manual: no GitHub write credentials for agents; local overrides in `.claude/settings.local.json`
