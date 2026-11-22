---
id: "00b"
title: Quality gates
depends_on: ["00a"]
prd_refs: [Q1, Q2, Q3, Q4, Q5, Q6, Q10, Q11, Q12, Q13, Q14, A4, A5, A6, A8, A9, A10, P1, P2, S4, S5, S6, W23, W25]
modules: [tooling]
---
# 00b — Quality gates

> Draft synthesised from the PRDs. Not grilled yet (W2). Status and readiness live in docs/BACKLOG.md.

## Problem Statement

Nobody reviews code before it reaches `main`, and there's no CI. The build has to do the gatekeeping. Without machine-checked gates, unattended agents would cross module boundaries, add N+1 queries and unindexed access paths, write tests that assert nothing, slip real identifiers into fixtures, and skip ADRs and manual updates. The owner also doesn't want production-grade gates: the checks must catch the bugs agents actually make, and stay fast enough for unattended runs.

## Solution

Every check the PRDs name, wired into three local tiers, each guard with a test proving it bites (W25):

- **Pre-commit (Q10):** format, lint, gitleaks secret scan.
- **Fast gate, `make check` (Q11):** type check, affected unit, integration and API tests, architecture tests, lint with security rules, the N+1 detector, the secret scan and the done check. The merge queue (00d) runs it per task.
- **Full gate, `make gate` (Q12):** all tests, coverage gates, mutation on the milestone's changed domain code, end-to-end journeys, the projection-timing test, the missing-index check, and a non-blocking dependency CVE report. It writes `gate-report.md` for the milestone report.

Plus the tools that back them: import-linter contracts, the SQLAlchemy N+1 detector, the `lazy="raise"` proof, the missing-index check with a small seed generator, the projection-timing harness with a 30-year fake price series generator, coverage and mutmut configuration, the fake-identifier check, Playwright with a smoke journey, strict type checking and lint rules with complexity limits, and the done check script.

## User Stories

1. As an agent, I want a pre-commit hook that formats, lints and scans for secrets, so that obvious problems never enter a commit (Q10, S4).
2. As an agent, I want `make check` to run every fast-gate check with one command, so that I know before the merge queue whether my task will land (Q11).
3. As the orchestrator, I want `make check` to exit non-zero on any failure with a readable summary, so that the merge queue can park or repair a task (00d).
4. As an agent, I want `make check` to run only the tests affected by my change, so that the fast gate stays fast on unattended runs.
5. As the owner, I want `make gate` to run the full milestone gate with one command, so that `/milestone` (00e) and I run the exact same checks (Q12).
6. As the owner, I want `make gate` to write `gate-report.md` listing each check's result, the coverage figures, the mutation kill rate, the projection timing and the CVE list, so that the milestone report has the facts.
7. As the owner, I want no CI and no nightly runs, so that every gate runs on my machine in the tiers above (Q13).
8. As an agent, I want import-linter contracts that fail when a domain imports from adapters or application, so that dependencies point inward only (A2).
9. As an agent, I want a contract that fails when a domain imports a framework, I/O library, the system clock or randomness, so that the domain stays pure (A3).
10. As an agent, I want a contract that fails when a module imports another module's internals instead of its published application interface, so that modules interact only through published interfaces (A6).
11. As an agent, I want a test that fails when one module's code touches another module's schema, so that A8 is enforced.
12. As an agent, I want a test that fails when anything beyond the listed items is added to the shared kernel, so that additions go through an ADR (A9).
13. As an agent, I want a test that fails when a money type holds a binary float, so that A10 can't be broken quietly.
14. As an agent, I want architecture rules for CQRS-lite and aggregates checked where a machine can check them (for example, query handlers not importing repositories), so that A4 and A5 don't depend on the reviewer alone.
15. As an agent, I want the N+1 detector always on in integration and end-to-end tests, failing any test where one query shape runs more than 3 times in one request or use case, so that N+1 queries never land (P2).
16. As an agent, I want a test proving that a lazy relationship access raises, so that lazy loading stays off (P2).
17. As the owner, I want the missing-index check to run `EXPLAIN` on every registered query against the small seed and fail when a filter or join column has no index, so that each new access path ships with its index (P2).
18. As an agent, I want a simple way to register a query for the missing-index check, so that adding a query and registering it is one step.
19. As an agent, I want a small-seed generator, so that the missing-index check and local development have realistic but fake data.
20. As an agent, I want a projection-timing harness with a 30-year fake daily price series generator, so that spec 08 only has to plug in the real projection (P1).
21. As the owner, I want the timing harness to report its duration in `gate-report.md`, so that every milestone report shows projection timing.
22. As the owner, I want backend branch coverage measured in one run over unit and integration tests, failing below 80%, so that the backend stays tested (Q1).
23. As the owner, I want frontend line coverage failing below 70%, so that the frontend stays tested (Q1).
24. As the owner, I want mutation testing on the milestone's changed backend domain files, failing below a 70% kill rate, so that tests prove they assert something (Q2).
25. As an agent, I want mutation to run only on changed domain files and only in the full gate, so that it doesn't slow every task.
26. As the owner, I want a test that scans fixtures, seeds and recorded responses for values shaped like e-mail addresses, IBANs or broker account numbers not on the fake list, so that real data never enters the repository (Q4, W23).
27. As an agent, I want a fake list I can add to, so that intentionally fake identifiers pass the check.
28. As the owner, I want Playwright configured for a desktop viewport, running one journey per file and one at a time, so that end-to-end tests are stable (Q12).
29. As an agent, I want a smoke journey that opens the SPA shell and sees the backend ready, so that the e2e setup is proven before features add journeys.
30. As an agent, I want pyright in strict mode, TypeScript strict, ruff and ESLint with zero warnings and an auto-formatter check, so that code style and types are never argued about (Q5).
31. As an agent, I want complexity limits (cyclomatic ≤ 10, function ≤ 50 lines, file ≤ 400 lines) enforced by the linters, so that functions stay small (Q6).
32. As an agent, I want ruff's security rules in the fast gate with zero warnings, so that common security mistakes fail the task (S5).
33. As the owner, I want gitleaks in both the pre-commit hook and the fast gate, so that a secret is caught even if the hook is bypassed (S4).
34. As the owner, I want pip-audit and `pnpm audit` listed in `gate-report.md` but never blocking, so that I see CVEs without stalling runs (S6).
35. As an agent, I want suppressions allowed only inline with a reason comment, and a check that fails a suppression without one, so that exemptions stay visible (Q14).
36. As the owner, I want the done check to fail a task whose user-facing code changed without a manual change, so that the manual stays current.
37. As the owner, I want the done check to fail a task that adds or updates no ADR, so that decisions get recorded.
38. As the owner, I want the done check to fail when the ADR index is out of date, so that the index lists every ADR.
39. As the owner, I want the done check to fail when the code-area-to-manual map points at something that no longer exists, so that the map doesn't rot.
40. As an agent, I want "no ADR because …" or "no manual change because …" in the commit message to satisfy the done check, so that small tasks aren't forced into empty ADRs.
41. As the owner, I want every guard to have a test that feeds it a known violation and expects it to fail, so that a guard that silently stopped working is caught (W25).
42. As the owner, I want every test kind in the architecture PRD's table to have a runner and at least one example from this spec on, so that later specs only add tests (Q3).
43. As the orchestrator, I want each gate's output to name the failing check and file, so that a repair round knows what to fix.

## Implementation Decisions

- **Tools (stack PRD).** ruff (lint, format, complexity, `S` security rules), pyright strict, pytest + pytest-cov (branch), testcontainers-python, Hypothesis, mutmut, import-linter; ESLint (with the TanStack Query plugin) + Prettier, Vitest + `@vitest/coverage-v8`, Playwright; gitleaks; pip-audit and `pnpm audit`.
- **Architecture tests (A2, A3, A6, A8, A9, A10, Q3).** import-linter contracts for layers, pure domain (forbidden imports: web framework, ORM, HTTP clients, `yfinance`, system clock, randomness), and module interaction through published `application` interfaces only. Pytest checks for what import-linter can't express: cross-schema access, the shared-kernel allowlist, no floats in money types, and where feasible CQRS-lite (query side doesn't import repositories) and no public setters on aggregates (A4, A5). Each rule is its own test.
- **N+1 detector (P2).** A SQLAlchemy `before_cursor_execute` listener normalises SQL to a query shape and fails a test when one shape runs more than the repeat threshold (3) in one request or use case. Always on in integration and e2e tests. The threshold comes from the agentic workflow PRD's Parameters table.
- **Lazy loading (P2).** A test proves a lazy relationship access raises under the `lazy="raise"` default set in 00a.
- **Missing-index check (P2).** A query registry; in `make gate`, each registered query runs under `EXPLAIN (FORMAT JSON)` against the small seed and fails on a filter or join column with no index. Plus a small-seed generator producing fake data.
- **Projection timing (P1).** A harness that loads a generated 30-year fake daily price series and times a pluggable projection, asserting under 1 s and writing the duration to `gate-report.md`. Until 08 wires the real projection, it runs a placeholder so the harness is proven.
- **Coverage (Q1).** One pytest run over unit and integration tests with branch coverage, failing below 80%. Vitest line coverage failing below 70%. Thresholds come from the Parameters table.
- **Mutation (Q2).** mutmut on the Python domain files changed since the milestone's starting commit, failing below a 70% kill rate. Full gate only.
- **Fake identifiers (Q4, W23).** A test scans fixtures, seeds and recorded responses for e-mail, IBAN and broker-account-number shapes, failing on any value not on a committed fake list.
- **End-to-end.** Playwright, desktop viewport, one journey per file, serial. A smoke journey against the 00a shell. The three critical journeys come in 01, 08 and 10.
- **Lint and types (Q5, Q6, S5).** Strictest modes, zero warnings, formatter checks, complexity limits as the PRD states.
- **Suppressions (Q14).** Inline only (`# noqa: …`, `# pragma: no cover`, `// eslint-disable-next-line …`); a check fails a suppression without a reason comment.
- **Pre-commit (Q10).** Format, lint, gitleaks. Kept light; no tests.
- **`make check` (Q11).** Types, affected unit/integration/API tests, architecture tests, lint with security rules, N+1 detector, gitleaks, done check. "Affected" is decided by the changed modules (see open questions).
- **`make gate` (Q12).** All tests, coverage, mutation, e2e, projection timing, missing-index check, CVE report. Writes `gate-report.md`.
- **Done check.** A script that compares the task's diff to the `main` it started from: user-facing code changed without a manual change; no ADR added or updated; ADR index out of date; code-area-to-manual map pointing at something missing. The escapes are "no ADR because …" and "no manual change because …" in the commit message. It reads `docs/adr/`, `docs/manual/` and the map from 00a.
- **Guard tests (W25).** Each guard gets a test that feeds it a deliberate violation (a fixture module breaking a contract, a repeated query, an unindexed query, a fake IBAN not on the list, a suppression without a reason, a diff missing an ADR) and expects failure.
- **ADRs to write.** Gate tiers and thresholds; how "affected tests" is decided; the query-registry approach for the missing-index check.

## Testing Decisions

- A good test checks behaviour through a public interface, with expected values from an independent source.
- **Seams (proposed — confirm in grill):**
  1. **Each gate's command-line entry point** (`make check`, `make gate`, the done check script): given a known-good tree it passes; given a tree with one planted violation it fails and names the check. This is the main seam and covers W25.
  2. **The N+1 detector and missing-index check as pytest fixtures:** tested by running a deliberately repeated query and a deliberately unindexed query against a container database.
  3. **The projection-timing harness's plug-in point:** tested with a placeholder projection and the 30-year series generator (series length, no gaps on trading days, deterministic from a seed).
- Planted violations live in test-only fixtures, never in the real modules.
- Prior art: the 00a kernel and API tests.

## Acceptance Criteria

- [ ] The pre-commit hook runs format, lint and gitleaks, and blocks a commit containing a planted secret.
- [ ] `make check` runs types, affected tests, architecture tests, lint with security rules, the N+1 detector, gitleaks and the done check, and exits non-zero naming the failing check.
- [ ] `make gate` runs all tests, coverage gates, mutation on changed domain files, e2e, projection timing, the missing-index check and the CVE report, and writes `gate-report.md`.
- [ ] The CVE report appears in `gate-report.md` and never fails `make gate`.
- [ ] import-linter and pytest architecture tests cover A2, A3, A6, A8, A9 and A10, plus A4/A5 where machine-checkable; each rule fails on a planted violation.
- [ ] The N+1 detector fails a test running one query shape more than 3 times in a request or use case.
- [ ] A test proves lazy relationship access raises.
- [ ] The missing-index check fails a registered query filtering on an unindexed column against the small seed.
- [ ] The small-seed generator runs from `make db-seed`.
- [ ] The projection-timing harness runs a placeholder projection on a generated 30-year series, asserts < 1 s and reports the duration.
- [ ] Backend branch coverage < 80% or frontend line coverage < 70% fails `make gate`.
- [ ] Mutation kill rate < 70% on changed domain files fails `make gate`.
- [ ] The fake-identifier check fails on a planted e-mail, IBAN or broker account number not on the fake list.
- [ ] Playwright runs the smoke journey, desktop viewport, serially.
- [ ] pyright strict, TS strict, ruff and ESLint run with zero warnings; complexity limits (≤ 10, ≤ 50 lines, ≤ 400 lines) fail a planted violation.
- [ ] A suppression without a reason comment fails the check.
- [ ] The done check fails each of its four rules on a planted diff and passes with the commit-message escapes.
- [ ] Every guard above has a test proving it bites (W25).

## Out of Scope

- Claude Code hooks (write limits, push denial, `.env` reads, merge-queue tickets) and sandbox settings → **00c**.
- The merge queue that calls `make check`, repair rounds and parking → **00d**.
- `/milestone` reading `gate-report.md`, the milestone review report → **00e**.
- The real projection in the timing test → **08**; accuracy and longevity added to it → **09**, **11**.
- The three critical e2e journeys → **01**, **08**, **10**.
- Parser sample-file tests → **05**.
- Load tests, web vitals, bundle size, API fuzzing, a blocking CVE gate → never (architecture PRD non-goals).

## Open Questions for the Grill

1. **How does `make check` choose "affected" tests?** Recommended: by changed modules: run the tests of every module with changed files plus the shared kernel's dependants, and always the architecture and API tests. Simple and predictable; no test-impact tooling.
2. **What base does the done check diff against?** Recommended: the merge base with `main` (the commit the task branched from after rebase), so it sees exactly the task's changes.
3. **What counts as "user-facing code" for the done check?** Recommended: frontend source and inbound HTTP adapters; backend internals don't need a manual change.
4. **How are queries registered for the missing-index check?** Recommended: read adapters register each query (name + statement + sample parameters) in a registry the check imports; an architecture-style test fails if a read adapter's query isn't registered.
5. **Mutation baseline.** "Changed since the milestone started": who records the milestone's starting commit? Recommended: `/milestone` (00e) records it in `.backlog/` run state; until 00e exists, `make gate` takes it as a parameter defaulting to the last tag or the root commit.
6. **Pre-commit framework.** Recommended: the `pre-commit` tool for hook management, since it runs ruff, Prettier and gitleaks without custom scripts.
7. **Frontend coverage before there are screens.** Recommended: enforce the 70% threshold from the start, since the shell is small; revisit only if it blocks 01.

## Further Notes

- Built supervised and sequentially (W26), after 00a. 00c can be built before or after this spec; 00d needs both.
- Keep gates lean (owner preference): nothing beyond what the PRDs list. Strictness lives in the design rules, which these gates enforce.
- Thresholds (3 repeats, 80%, 70%, 70%, 1 s) come from the agentic workflow PRD's Parameters table; keep them in one config place so a change there is one edit.
