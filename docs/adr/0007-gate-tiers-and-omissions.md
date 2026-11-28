# 0007. Gate tiers and deliberate omissions

- **Status:** accepted
- **Date:** 2026-11-22

## Context

Spec 00b adds quality gates so agent-written code is checked the same way every time. Gates must be fast enough to run on every task, and slow checks must not be skipped just because they are slow. The PRDs list more checks than 00b builds.

## Decision

Three tiers:

1. **Pre-commit hook** (`make hooks`): ruff check and format, Prettier, gitleaks on staged changes. No tests. Seconds.
2. **`make check`** (`scripts/check.sh`): lint (ruff check and format check, ESLint, Prettier check), typecheck (pyright strict, `tsc`), all backend tests (architecture, N+1, fake identifiers, guard tests), all frontend tests, gitleaks over the committed history, codegen no-diff. Steps run in order; each prints its name and the first failure exits non-zero naming the step. Needs no `.env` and no running stack (tests use testcontainers). Runs on every task.
3. **`make gate`** (`scripts/gate.sh`): `make check` with coverage collected in the test steps (report only, no threshold), then a throwaway Compose project (`projector-gate`, own ports, env file under `.gate/`) with Playwright journeys (Chromium, desktop, serial, one journey per file), always torn down. Writes `gate-report.md` (git-ignored). Runs at milestones.

All tests run every time. Affected-test selection is not used: the suite is small and selection can hide breakage.

Deliberately left out of 00b, with reasons. The PRDs still list them.

- **Mutation testing:** slow and noisy at this size; revisit when the domain has substance.
- **Coverage thresholds:** a number invites gaming; coverage is reported only.
- **Missing-index check and query registry:** needs real tables and queries to be meaningful; comes with the first modules that query.
- **CVE report:** no dependency surface worth scanning yet; add when there is something to act on.
- **Suppression-reason check:** ruff and pyright ignores are reviewed by hand for now.
- **Done check** (user-facing change vs code-area map): needs real manual pages (first from 01).
- **Affected-test selection:** see above.
- **Projection timing:** belongs with the valuation work in spec 08.

gitleaks runs as `gitleaks git` (committed history) in `make check`, not `gitleaks dir`, so it never reads git-ignored private data such as `private/`; uncommitted changes are covered by the pre-commit hook.

## Consequences

- One command gates every task; the milestone gate adds a real browser and coverage numbers.
- New journeys (01, 08, 10) add files under `frontend/e2e/`; the gate picks them up.
- Each omission above needs its own decision when it is picked up; until then the PRD text is ahead of the tooling.

## Update 2026-11-28 (spec 13 ticket 04): random backend test order in the gate

`pytest-randomly` is a backend dev dependency, switched off by default with `-p no:randomly` in the pytest `addopts`, so `make check`, the merge queue and normal runs keep file order. The milestone gate turns it on: once the owner applies the gate patch (`.backlog/13/owner-patches/04-gate-random-order.patch`, an edit to `scripts/gate.sh`, which agents may not edit), `make gate` runs the backend tests with `-p randomly --randomly-seed=<seed>`. A later `-p randomly` re-enables the plugin that `addopts` blocked (pytest 8.1 or later). The seed is `GATE_TEST_SEED` if set, otherwise random; the gate echoes it and writes a "Backend test order" section into `gate-report.md` with the seed and a replay command (`GATE_TEST_SEED=<seed> make gate`, or `cd backend && uv run pytest -p randomly --randomly-seed=<seed>`). The section says "confirmed" only when pytest-randomly's `Using --randomly-seed=<seed>` header is in the backend test log. Until the patch is applied, the gate runs in file order like `make check`. Apply the patch only after pytest-randomly has landed, or the backend-tests step fails on import.
