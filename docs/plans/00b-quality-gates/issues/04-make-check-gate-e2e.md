# 04: make check, make gate and the Playwright smoke

**Spec:** docs/specs/00b-quality-gates.md (Grill Decision 4)

**What to build:** One fast command that gates every task, and a full gate that adds a browser journey against a throwaway Compose stack and writes `gate-report.md`.

**Blocked by:** 02, 03

**Status:** ready-for-agent

- [ ] `make check`: format/lint checks, pyright, tsc, ESLint, all backend + frontend tests, gitleaks over the tree, codegen no-diff; prints each step and exits non-zero naming the failing one
- [ ] Playwright (Chromium, desktop viewport, serial, one journey per file) smoke: shell shows "Backend ready"
- [ ] `make gate`: `make check`, then a throwaway Compose project (own name/ports via ENV_FILE) → e2e → teardown; coverage collected (no threshold); writes `gate-report.md` (git-ignored)
- [ ] ADR: gate tiers and deliberate omissions; index updated; CLAUDE.md make table updated
