# 04: Sandbox, settings and activation

**Spec:** docs/specs/00c-agent-guardrails.md (Grill Decision 7)

**What to build:** The committed `.claude/settings.json` turns on the sandbox (writes limited to the worktree, network allowlist), registers the hooks from 01–02, and denies editing settings and hooks — and the normal dev loop (`make check`, uv, pnpm, Docker) still works inside it.

**Blocked by:** 02, 03

**Status:** done

- [x] Sandbox on; network allowlist per the agentic workflow PRD Parameters table (PyPI, npm, Docker Hub/GHCR, GitHub read, Anthropic API, Yahoo Finance)
- [x] Hooks registered (PreToolUse write, secret-read, git guards); permission denies for `git push`, editing `.claude/settings.json` and the hook scripts
- [x] `make check` passes inside a sandboxed session (caches, Docker socket and testcontainers allowed as needed, documented)
- [x] ADRs: agent guardrails and what they deny; network allowlist. Manual: no GitHub write credentials for agents; local overrides in `.claude/settings.local.json`

**Activation notes (2026-11-22):** verified live in the implementing session: the git guard denied `git push --dry-run origin main`; the Read tool read `.env.example` and was refused `.env`; sandboxed writes to `$HOME` failed with "Operation not permitted"; `make check` passed sandboxed (TMPDIR `/tmp/claude-501`, testcontainers through the allowed Docker socket). Left for the owner: set `sandbox.network.strictAllowlist: true` in `~/.claude/settings.json` (an auto-mode session reached `http://example.com`), and add `sandbox.filesystem.allowRead: ["./.env.example"]` (the sandbox ignores the `!.env.example` carve-out, which also breaks pre-commit's stash when other files have unstaged edits). See ADR 0009/0010.
