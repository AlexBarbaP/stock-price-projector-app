# 01: Lint, format, types and pre-commit

**Spec:** docs/specs/00b-quality-gates.md (Grill Decisions 5, 6)

**What to build:** Strict type checking and a pragmatic lint/format setup for backend and frontend, enforced by a pre-commit hook that also blocks secrets. The existing 00a code passes them.

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent

- [ ] ruff: curated rules (E, F, I, B, UP, S, SIM, N, RUF, C90 max-complexity 10) + ruff format; existing code passes
- [ ] pyright strict over backend src and tests; existing code passes (fix types, don't blanket-ignore)
- [ ] ESLint (recommended + TypeScript + `@tanstack/eslint-plugin-query`) and Prettier for frontend; existing code passes; generated client excluded
- [ ] `pre-commit` framework config running ruff (lint + format), Prettier and gitleaks; installed via uv dev tool; documented
- [ ] Guard tests: a planted over-complex function fails ruff C90; a planted secret fails gitleaks
