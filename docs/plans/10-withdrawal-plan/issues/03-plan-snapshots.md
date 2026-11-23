# 03: Recalculate and store plan snapshots

**Spec:** docs/specs/10-withdrawal-plan.md (Grill Decisions override the body)
**Plan:** docs/plans/10-withdrawal-plan/plan.md ("Contracts with other specs" is binding)

**What to build:** Wires the planning function to real inputs and storage: `RecalculatePlan(trigger)` loads the Withdrawal year and settings, reads `PortfolioApi.holdings()`, `PortfolioApi.cash_flows(year)` and `ValuationApi.window_valuations(held symbols, SellWindow.months(1))` (one call each), runs `plan_withdrawals`, and stores a new `Plan` snapshot unless the inputs fingerprint equals the latest one (Grill Decision 5). Serves the current plan and its history.

**Blocked by:** 01, 02

**Status:** open

- [ ] Additive migration: `plan_snapshot` (id, year, created_at, trigger, inputs_fingerprint, label, weighted score, multiplier, summary amounts; index (year, created_at desc)), `plan_month`, `plan_sale`, `plan_skip`; relationships `lazy="raise"`, loaded with IN-list queries
- [ ] Outbound ports `PortfolioReader` and `ValuationReader` in `withdrawal.application.ports.outbound`, adapters calling `PortfolioApi` / `ValuationApi`; fakes for tests
- [ ] Withdrawn per month = Σ sell `net_amount` (+ dividends when the flag is on); local dates Europe/Amsterdam from the Clock port; no target → no snapshot
- [ ] Publishes `PlanRecalculated` (fields as in the plan's Contracts) through `EventPublisher` in the same unit of work as the snapshot; nothing published when no snapshot is stored
- [ ] `GET /api/v1/withdrawal/plan` (`status` `ok`/`no-target`, summary, past/current/future months, sales, skips, label, multiplier) and `GET /api/v1/withdrawal/plan/history` (cursor-paginated, latest first); if no snapshot exists yet for the year, GET computes and stores one
- [ ] The target and scaling commands from 02 now trigger `RecalculatePlan`
- [ ] Tests at seam 2 with fake `PortfolioApi`/`ValuationApi`: E3 and E4 through the API; same inputs twice → one snapshot; history order; `no-target`; event in the outbox; N+1 detector passes with 10 held symbols
- [ ] `make codegen` diff committed; ADR (doc-writer): plan snapshots deduplicated by inputs fingerprint
