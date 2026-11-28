# Plan: 13 Cleanup — quoted closes, open questions and agent guardrails

**Spec:** [docs/specs/13-cleanup-closes-and-guardrails.md](../../specs/13-cleanup-closes-and-guardrails.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-28.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Guardrails: ESLint parsing ban, agent and plan-skill rules, context-map edge test, pytest-randomly | 270 |
| M2 | Quoted closes for Box 3, the baseline and past Portfolio value; currency problems; correctness fixes | 520 |
| M3 | Withdrawal and settings-rerun tidy-ups; frontend polish | 220 |
| cleanup | Run-time tasks added during the build | 0 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | eslint-number-parsing | ESLint ban on hand-rolled number parsing, integer-input parser | — | standard | ✓ | | 80 | M1 |
| 02 | agent-rules | Mutation check, git rule, ADR grep, plan-skill rules, squash trailer | — | standard | | | 60 | M1 |
| 03 | context-map-edge-test | Context map edges checked against real subscriptions | — | standard | | | 120 | M1 |
| 04 | random-test-order | pytest-randomly installed, off by default | — | standard | | | 10 | M1 |
| 05 | quoted-close-storage | Quoted closes stored, published and re-fetched at start | — | complex | | ✓ | 250 | M2 |
| 06 | box3-quoted-closes | Box 3 on Quoted closes, 7-day window, non-EUR refused | 05 | standard | | | 80 | M2 |
| 07 | baseline-quoted-closes | Baseline on Quoted closes, non-EUR refused | 05 | standard | | | 60 | M2 |
| 08 | portfolio-value-quoted-closes | Past Portfolio value on Quoted closes | 05 | standard | | | 50 | M2 |
| 09 | test-order-leak | Plan-month alert tests independent of test order | 04 | complex | | | 30 | M2 |
| 10 | chain-small-fixes | Compute pool shutdown, English month names, latest plan date, two documented limits | — | standard | | | 50 | M2 |
| 11 | withdrawal-tidy | Typed history stamp, projector port, owner-today helper, dead restore | 07, 10 | standard | | | 80 | M3 |
| 12 | rerun-and-chain-test-nits | Settings-rerun nits and daily-chain test nits | 10 | standard | | | 60 | M3 |
| 13 | frontend-polish | Positive limit-price frame, snapshot polling, baseline captions | 01 | standard | ✓ | | 80 | M3 |

Table rules (machine-read) are those of the 00e plan.

## Contracts

- **Marketdata published interface** (ticket 05; read by 06, 07, 08):
  - `quoted_close_series(symbol_id, period)` and `quoted_close_series_batch(symbol_ids, period)` return the same `PriceSeries` shape as the adjusted functions. Each point is a Quoted close; a day without one is left out.
  - The adjusted functions and `price_history_stamps` are unchanged.
- **Currency problem** (tickets 06 and 07): 422 with `type` `currency-not-supported`, built with `ProblemError`. Extensions: `symbol_id` and `currency`. The detail reads "<Symbol> is quoted in <CUR>; the app handles EUR only."
- **Owner step after ticket 04 lands:** the owner applies `.backlog/13/owner-patches/04-gate-random-order.patch`, which switches random order on at `make gate` with a recorded seed. The doc-writer of ticket 04 describes the gate behaviour in ADR 0007 and the CLAUDE.md `make gate` row as "after the owner's gate patch".
- **Docs-task changes already on this branch:** owner patches 02 (merge-tree pre-check in `make ready`) and 03 (squashed-docs trailer), with ADR 0008 and ADR 0015 updates and the CLAUDE.md `make ready` row. P2 to P4 are marked Done. The spec 11 wording now says "exactly".

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
