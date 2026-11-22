---
id: "00b"
title: Quality gates
depends_on: ["00a"]
prd_refs: [Q3, Q4, Q5, Q6, Q10, Q11, Q12, A4, A5, A6, A8, A9, A10, P2, S4, S5, W23, W25]
modules: [tooling]
---
# 00b — Quality gates

> Grilled and approved on 2026-11-22 with a **lean scope**: the owner wants few, fast post-build checks, and the design guards (hexagonal, clean architecture, DDD) kept firm. Decisions are in "Grill Decisions" below. Status and readiness live in docs/BACKLOG.md.

## Problem Statement

Nobody reviews code before it reaches `main`, and there's no CI. The build has to do the gatekeeping. Without machine-checked gates, unattended agents would cross module boundaries, break the pure domain, add N+1 queries, and slip real identifiers into fixtures. The owner doesn't want production-grade gates: the checks must catch the bugs agents actually make, and stay fast enough for unattended runs.

## Solution

Three local tiers, each guard with a test proving it bites (W25):

- **Pre-commit (Q10):** the `pre-commit` tool runs ruff (lint + format), Prettier and gitleaks. No tests.
- **Fast gate, `make check` (Q11):** format and lint checks, pyright strict + `tsc` + ESLint, **all** backend and frontend tests (including architecture tests, the N+1 detector and the fake-identifier check), gitleaks over committed history (`make check`) and staged changes (pre-commit hook), and the codegen no-diff check. The merge queue (00d) runs it per task.
- **Full gate, `make gate` (Q12):** `make check`, then the Playwright e2e journeys against a throwaway Compose stack, plus a coverage report with no threshold. Writes `gate-report.md`.

## User Stories

1. As the owner, I want a commit containing a secret to be blocked, so that no credential ever enters git history.
2. As the owner, I want one fast command (`make check`) that says pass or fail and names the failing step, so that agents and the merge queue can gate every task.
3. As the owner, I want `make gate` to run the browser journeys and write `gate-report.md`, so that each milestone ends with an end-to-end proof.
4. As the owner, I want the design rules machine-checked, so that unattended agents can't erode the hexagonal modules, the pure domain, per-module schemas, the shared-kernel allowlist or decimal money.
5. As an agent, I want a test to fail when a query shape repeats more than 3 times in one request or use case, so that N+1s are caught before they ship (P2).
6. As an agent, I want a test proving lazy relationship loading raises, so that the `lazy="raise"` default from 00a is trusted.
7. As the owner, I want fixtures and seeds scanned for e-mail, IBAN and broker-account shapes not on a fake list, so that real personal data never lands in the repo (W23).
8. As an agent, I want strict type checking and a pragmatic lint rule set with complexity limits, so that bugs are caught without lint noise.
9. As the owner, I want every guard to have a test feeding it a planted violation, so that I know each guard actually bites (W25).

## Grill Decisions

Grilled on 2026-11-22.

1. **Scope: lean.** Keep pre-commit, strict types, pragmatic lint, architecture tests, the N+1 detector and lazy-raise proof, the fake-identifier check, the Playwright smoke, `make check` / `make gate`. **Dropped:** mutation testing, coverage thresholds (coverage is still reported), the missing-index check and query registry, the CVE report, the suppression-reason check, the done check.
2. **Affected tests: none.** `make check` runs the whole suite (about 3 s today). Revisit by ADR if `make check` goes over ~2 minutes.
3. **Projection-timing harness: deferred to 08**, built as a normal test with the real projection. F36 still holds.
4. **Tiers.** `make check` = fast (format/lint, types, all tests, architecture, N+1, fake identifiers, gitleaks over committed history (`make check`) and staged changes (pre-commit hook), codegen no-diff). `make gate` = `make check` + Playwright e2e against a throwaway Compose stack + coverage report (no threshold) → `gate-report.md`.
5. **Pre-commit:** the `pre-commit` framework (installed as a uv dev tool) with ruff, Prettier and gitleaks.
6. **Strictness:** pyright strict and TypeScript strict. ruff with a curated rule set (E, F, I, B, UP, S, SIM, N, RUF, C90 with max complexity 10). ESLint recommended + the TanStack Query plugin. Zero errors; warnings allowed.

## Implementation Decisions

- **Tools.** ruff, pyright, pytest + pytest-cov (report only), testcontainers, Hypothesis, import-linter; ESLint (+ `@tanstack/eslint-plugin-query`) + Prettier, Vitest + `@vitest/coverage-v8` (report only), Playwright (Chromium); gitleaks; the `pre-commit` framework.
- **Architecture tests (A2, A3, A6, A8, A9, A10, A4/A5 where feasible).** import-linter contracts: per-module layers (adapters → application → domain), pure domain (no FastAPI, Starlette, SQLAlchemy, Pydantic, HTTP clients, `yfinance`, `datetime.now`-style system clock, `random`, `uuid` generation), shared kernel stdlib-only, and modules importing each other only through `application.api`. Pytest checks for what import-linter can't express: no cross-schema references in models and migrations, the shared-kernel allowlist (exactly Money, Currency, ISIN, SymbolId, DateRange, Clock + errors/rounding per ADR 0003), no `float` annotations in money types, and where feasible CQRS-lite (query side doesn't import repositories) and no public setters on aggregates. Each rule is its own test.
- **N+1 detector (P2).** A SQLAlchemy `before_cursor_execute` listener normalises SQL to a query shape and fails a test when one shape runs more than 3 times in one request or use case. Always on for every test-client HTTP request; use-case tests outside HTTP use `query_budget()`.
- **Lazy loading (P2).** The 00a test proving lazy access raises stays and is counted as this guard's proof.
- **Fake identifiers (Q4, W23).** A test scans fixtures, seeds and recorded responses for e-mail, IBAN and broker-account-number shapes, failing on any value not on a committed fake list.
- **End-to-end.** Playwright, desktop viewport, one journey per file, serial. A smoke journey against the 00a shell ("Backend ready"). `make gate` brings up a throwaway Compose project (distinct name and ports via `ENV_FILE`), runs the journeys, tears it down. The three critical journeys come in 01, 08 and 10.
- **Codegen no-diff** (from 00a's `make codegen-check`) is part of `make check`.
- **Failure output.** Each step of `make check` / `make gate` prints its name; the first failure exits non-zero naming the step.
- **Guard tests (W25).** Each guard gets a test that feeds it a deliberate violation (a fixture package breaking a contract, a repeated query, a fake IBAN not on the list, a planted secret for gitleaks, a function over the complexity limit) and expects failure. Planted violations live in test-only fixtures, never in real modules.
- **ADR to write.** Gate tiers and what was deliberately left out (and why), including "run all tests" over affected selection.

## Testing Decisions

- A good test checks behaviour through a public interface, with expected values from an independent source.
- **Seams:**
  1. **Each guard's entry point** (import-linter contracts, the pytest architecture checks, the fake-identifier scanner, gitleaks config, ruff complexity): given a planted violation in a test fixture, it fails and names the rule; on the real tree it passes.
  2. **The N+1 detector as a pytest fixture:** a deliberately repeated query against a container database fails; a single batched query passes.
  3. **The gates as commands:** `make check` and `make gate` pass on the real tree; `make gate` produces `gate-report.md` with the e2e result and coverage numbers.
- Prior art: the 00a kernel, API and migration tests.

## Acceptance Criteria

- [ ] The pre-commit hook runs ruff (lint + format), Prettier and gitleaks, and blocks a commit containing a planted secret.
- [ ] `make check` runs format/lint checks, pyright strict, `tsc`, ESLint, all backend and frontend tests, architecture tests, the N+1 detector, the fake-identifier check, gitleaks over committed history (`make check`) and staged changes (pre-commit hook) and the codegen no-diff check, and exits non-zero naming the failing step.
- [ ] `make gate` runs `make check`, then Playwright e2e against a throwaway Compose stack, collects coverage (no threshold), and writes `gate-report.md`.
- [ ] import-linter and pytest architecture tests cover A2, A3, A6, A8, A9 and A10, plus A4/A5 where machine-checkable; each rule fails on a planted violation.
- [ ] The N+1 detector fails a test running one query shape more than 3 times in a request or use case.
- [ ] A test proves lazy relationship access raises.
- [ ] The fake-identifier check fails on a planted e-mail, IBAN or broker account number not on the fake list.
- [ ] Playwright runs the smoke journey (shell shows "Backend ready"), desktop viewport, serially.
- [ ] pyright strict and TS strict pass; ruff (curated rules, complexity ≤ 10) and ESLint pass with zero errors; a planted over-complex function fails.
- [ ] Every guard above has a test proving it bites (W25).
- [ ] ADR for gate tiers and deliberate omissions is written and indexed.

## Out of Scope

- Claude Code hooks (write limits, push denial, `.env` reads, merge-queue tickets) and sandbox settings → **00c**.
- The merge queue that calls `make check`, repair rounds and parking → **00d**.
- `/milestone` reading `gate-report.md`, the milestone review report → **00e**.
- The projection-timing test → **08**; accuracy and longevity added to it → **09**, **11**.
- The three critical e2e journeys → **01**, **08**, **10**.
- Parser sample-file tests → **05**.
- Dropped by the grill (lean scope): mutation testing, coverage thresholds, the missing-index check and query registry, CVE reporting, the suppression-reason check, the done check, affected-test selection.
- Load tests, web vitals, bundle size, API fuzzing → never (architecture PRD non-goals).

## Further Notes

- Built supervised and sequentially (W26).
- The PRDs still list the dropped gates (Q1, Q2, Q13, Q14, P1 harness, the done check). The ADR from this spec records the decision; the PRDs can be amended when the owner next revises them.
