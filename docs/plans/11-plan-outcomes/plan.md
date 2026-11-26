# Plan: 11 Plan outcomes: baseline and longevity

**Spec:** [docs/specs/11-plan-outcomes.md](../../specs/11-plan-outcomes.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Baseline comparison and longevity projection, pure functions to panels, with the yearly lifetime snapshot and the P1 timing extension | 1900 |
| cleanup | Run-time tasks added during the build | 0 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | baseline-function | Pure baseline comparison function with the worked examples | — | complex | | | 250 | M1 |
| 02 | baseline-api | Baseline per year through the API | 01 | standard | | | 300 | M1 |
| 03 | longevity-functions | Pure longevity functions: combined series, seed, percentiles, years lasted | — | complex | | | 200 | M1 |
| 04 | longevity-projection | `ProjectLongevity` on `ValuationApi.simulate_gbm`, lifetime snapshots, API, P1 timing | 03 | complex | | ✓ | 450 | M1 |
| 05 | baseline-panel | Baseline panel on the Withdrawal plan screen | 02 | standard | ✓ | | 350 | M1 |
| 06 | longevity-panel | Longevity panel with what-if target and yearly snapshots | 04 | standard | ✓ | | 350 | M1 |
| 07 | longevity-cache-timing | Longevity cache and timing | — | standard |  |  | 160 | cleanup |
| 08 | baseline-robustness | Baseline robustness and tests | — | standard |  |  | 100 | cleanup |
| 09 | panels-tidy | Withdrawal panels tidy | — | standard | ✓ |  | 60 | cleanup |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

Spec 10 must be `done` before this plan builds (its `withdrawal` schema, `PlanRecalculated` and Withdrawal plan screen are reused).

## Coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| Per year with sales: actual average price and proceeds against the equal-monthly baseline at first trading-day closes | 01, 02, 05 |
| Current year shows months so far; years without sales show an empty state | 01, 02, 05 |
| Longevity median and pessimistic years at the yearly target, seeded Monte Carlo over the Max period | 03, 04, 06 |
| Target or holdings change updates longevity; what-if target without saving | 04, 06 |
| Yearly projected lifetime stored | 04, 06 |
| F35 notice on both panels; table alternative for charts | 05, 06 |
| P1 timing test includes longevity, under 1 s | 04 |
| `openapi.json` and client updated; manual explains both views | 02, 04 (codegen); 05, 06 (manual) |

## Contracts with other specs

Upstream names marked *assumed* are not fixed in that spec's Grill Decisions yet; the implementer adapts the outbound adapter if the upstream plan differs, never the domain.

**Consumed**

| From | Name | Assumed shape |
| --- | --- | --- |
| 04 | `PortfolioApi.cash_flows(period: DateRange \| None) -> Sequence[CashFlow]` | Sells with `trade_date`, `symbol_id`, `quantity`, `gross_amount` (quantity × price). |
| 04 | `PortfolioApi.holdings() -> HoldingsView` | `symbol_id`, `shares`, `current_value`. |
| 03 | `MarketdataApi.adjusted_close_series(symbol_id, period: DateRange) -> PriceSeries` | As in 03 Grill Decision 13 (`points: Sequence[PricePoint(day, close)]`). |
| 03 / 12 | `MarketdataApi.adjusted_close_series_batch(symbol_ids, period: DateRange) -> Mapping[SymbolId, PriceSeries]` | *Assumed.* One query for many symbols, so the N+1 detector passes with more than 3 held symbols. Spec 12 (Grill Decision 19) plans the same batch variant; whichever of 11 and 12 builds first adds it to `marketdata`'s published interface (ticket 02 here) under this name. |
| 08 | `ValuationApi.simulate_gbm(request: GbmSimulationRequest) -> GbmSimulationResult` | *Assumed* (owner decision: the published seeded GBM primitive). `GbmSimulationRequest(daily_values: Sequence[Decimal], start_value: Decimal, monthly_withdrawal: Decimal, paths: int, horizon_months: int, seed: int)`: drift and volatility estimated from the series' daily log returns (252 trading days a year); each month grows first, then withdraws; a withdrawal is paid only if the value before it is at least the withdrawal (exact coverage), and months paid are capped at the horizon (ADR 0045). `GbmSimulationResult(drift_annual: float, volatility_annual: float, months_paid: tuple[int, ...])`, one entry per path, equal to `horizon_months` when not depleted. A flat series gives zero drift and volatility. If 08's plan exposes only plain price paths, ticket 04 here raises it as a hard stop (`agent`) rather than writing a second GBM. |
| 08 | P1 timing test (the projection timing test from 08, extended by 09) | *Assumed* one test file in `backend/tests/` that times the live projection; ticket 04 adds the longevity call. |
| 10 | `PlanRecalculated`, `RecalculatePlan`, `WithdrawalYear`, the Withdrawal plan screen and its `AdviceNotice` | As in plan 10's Contracts. |

**Published**

| Kind | Name | Notes |
| --- | --- | --- |
| HTTP | `GET /api/v1/withdrawal/baseline?cursor=&limit=` | One item per year with sales, latest first: per symbol actual and baseline average price and proceeds, difference € and %, flagged months; total proceeds. |
| HTTP | `GET /api/v1/withdrawal/longevity?target=` | Median and pessimistic years (or `beyond_horizon`), paths, horizon, percentile, history start date, drift and volatility, as-of price date; `target` optional (what-if, never stored). |
| HTTP | `GET /api/v1/withdrawal/lifetime-snapshots?cursor=&limit=` | One per year, latest first. |
| Aggregate | `LifetimeSnapshot` (per year, `withdrawal` schema) | Refreshed by withdrawal's own `PlanRecalculated` handler. |
| Events | none new | |
| Dashboard / Settings | none | Both panels live on the Withdrawal plan screen. |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | Where does the yearly lifetime snapshot get written? | On every longevity read; handler on `PlanRecalculated` | Handler on `PlanRecalculated` | Keeps the query side read-only (A4); the plan recalculates on every holdings and target change. |
| 2026-11-23 | plan | Longevity cache: table or in process? | Table in `withdrawal`; in-process LRU | In-process LRU | One user, one process; the simulation fits P1 anyway; no extra schema. |
| 2026-11-23 | plan | One milestone or two? | Two; one | One (≈1,900 lines) | Fits the ≈2,000-line milestone size. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-26 | 01 | Baseline comparison: what if a symbol has no First trading-day close in any month of the range? | Raise; baseline None for that symbol and totals over compared symbols only; count it at its actual proceeds | Baseline figures None for that symbol (all months flagged); total actual, baseline and difference sum only the symbols that have a baseline | Grill Decision 10 excludes and flags months without a close; with no month left there is no baseline, and mixing an uncompared symbol into the totals would skew the difference |
| 2026-11-26 | 01 | Does the pure baseline function round its results? | Round in the domain; return unrounded Decimals and round at the API boundary | Unrounded; ticket 02 rounds (money 2 dp, prices 4 dp, percent 2 dp) | ADR 0004 rounds only at the boundary when stored or shown; monthly baseline amounts stay exactly T_s / M as Grill Decision 9 defines |
| 2026-11-26 | 01 | Baseline difference percent: relative to what? | Baseline proceeds; actual proceeds | Baseline proceeds | Grill Decision 12: +120 / 2,880 = +4.17%, +420 / 3,780 = +11.11% |
| 2026-11-26 | 01 | Sales outside the year or after today passed to the baseline function? | Ignore; refuse with InvalidValueError | Refuse with InvalidValueError | The use case filters sales by year; a mismatch is a caller bug, and a sale after today would break the current-year range |
| 2026-11-26 | 03 | Combined value series: a day on which a held Symbol has no close (different exchange holidays)? | Drop the day (days every held Symbol has a close); carry the last close forward | Drop the day | Matches 'common history' literally; carrying forward adds zero-return days that understate volatility |
| 2026-11-26 | 03 | How does LongevityResult tell a not-depleted path, given simulate_gbm reports months_paid = horizon (not horizon + 1 as plan Contracts assumed)? | months_paid >= horizon is beyond the horizon; require horizon + 1 | months_paid >= horizon is beyond the horizon | Code and ADR 0045 win over the plan; a path that paid every month of the horizon lasts at least 50 years either way |
| 2026-11-26 | 03 | How is 'no holdings -> 0 years' expressed? | LongevityResult.no_holdings(horizon); from_months_paid with an empty sequence | LongevityResult.no_holdings(horizon) | Explicit constructor; an empty months_paid stays an error so a lost simulation result is never shown as 0 years |
| 2026-11-26 | 03 | What is the holdings fingerprint fed to the seed (and ticket 04's cache key)? | Held Symbols' shares sorted by Symbol, normalized (symbol:shares,...); include current values | Held Symbols' shares sorted by Symbol, normalized | Prices are covered by the last price date in the seed; normalizing makes 10 and 10.000 shares the same input; zero-share Symbols are not held |
| 2026-11-26 | 03 | Monthly step order and coverage: spec's withdraw-then-grow with 0.01 tolerance, or ADR 0045's grow-then-withdraw exact? | spec wording\|ADR 0045 | ADR 0045 | simulate_gbm already implements it; equal at zero drift, at most a month or two otherwise; reviewer verified the spec's worked examples hold. Spec/plan wording aligned in 11-99-close |
| 2026-11-26 | 04 | What start value does the longevity simulation take? | Sum of the portfolio's current values; last value of the combined daily series | Last value of the combined daily series (current shares x last stored close) | The cache key and seed (fingerprint, target, paths, horizon, last price date) then determine every input, so cached and recomputed results agree; intraday quotes cannot make a cached result stale. |
| 2026-11-26 | 04 | Is the monthly withdrawal target / 12 rounded? | Unrounded; rounded to the cent | Rounded to the cent (ROUND_HALF_EVEN) | Money crosses the boundary at 2 dp (ADR 0004); unrounded thirds leave float residue that can drop the last exact-coverage month (EUR 100k / 10k must give 120 months). |
| 2026-11-26 | 04 | What does longevity answer when held ETFs share fewer than 3 days of closes, or there is no target? | Error; 0 years; status no-history / no-target | 200 with status no-history (or no-target), no result; no Lifetime snapshot stored | simulate_gbm rejects under 3 values; 0 years would be a false answer; matches the plan endpoint's no-target status. |
| 2026-11-26 | 04 | How is the beyond-horizon flag stored on lifetime_snapshot? | Boolean columns per case; horizon_months column, beyond = months == horizon | horizon_months column; beyond derived | LongevityResult caps months at the horizon, so months == horizon is exactly beyond; one column cannot disagree with the months. |
| 2026-11-26 | 04 | Where do the longevity endpoints and cache live? | In withdrawal http.py and app.state; separate longevity_http router and a module-level LRU in wiring | Separate router adapters/inbound/longevity_http.py; one module-level InProcessLongevityCache in wiring shared by HTTP and the PlanRecalculated handler | Keeps 11-02's baseline additions to http.py conflict-free; one process, one user. |
| 2026-11-26 | 04 | How does the P1 timing include longevity? | Longevity alone; ProjectSymbol plus longevity | Both: longevity alone at worst cases (25 holdings x 30 years, 10,000 paths, 600 months, depleting and never-depleting targets, cold cache) and the sum of ProjectSymbol's and longevity's best times | Spec words it as the live projection including longevity; spec 09's lesson is to time each worst-case dimension. |
| 2026-11-26 | 02 | Baseline input edge cases | fail\|skip sells without quantity/symbol, ignore sales after today, first stored point of a month is its first trading-day close, year cursor within MIN_YEAR..MAX_YEAR | skip sells without quantity/symbol, ignore sales after today, first stored point of a month is its first trading-day close, year cursor within MIN_YEAR..MAX_YEAR | Implementer's choices for 11-02; reviewer to confirm |
| 2026-11-26 | 02 | Baseline first trading-day close: adjusted (only stored) or quoted (needs marketdata to store quoted closes)? | adjusted now, owner decides later\|add quoted-close storage now | adjusted now, owner decides later | Ticket and plan name the adjusted batch call; quoted closes need a marketdata schema change outside spec 11. Grouped with spec 07's Box 3 adjusted-vs-quoted owner question |
| 2026-11-26 | 05 | Chart content and longevity scope | totals per year bars; per-symbol bars | totals per year (actual vs baseline proceeds), per-symbol detail in tables; no longevity part in this ticket | Ticket lists only the baseline panel; API totals are already per year |
| 2026-11-26 | 04 | Squashed merge round puts docs under the implementer commit (role check) | accept \| split commits | accept | Standing merge-and-squash repair; docs already reviewed via the doc-writer check before the squash |
| 2026-11-26 | 05 | Baseline panel hidden when no yearly target is set (review 05-r1 N4) | show panel regardless of target \| keep hidden | show panel regardless of target | The baseline compares actual sales to a buy-and-hold baseline and does not depend on the target |
| 2026-11-26 | 05 | Run a round-2 review for 11-05 fixes? | skip \| run | skip | Lean checks: fixes are small, prescribed by the review and each pinned by a test; frontend-only, no numerics or platform change |
| 2026-11-26 | 05 | Squashed merge round puts docs under the implementer commit (role check) | accept \| split commits | accept | Standing merge-and-squash repair; docs passed the doc-writer check before the squash |
| 2026-11-26 | 06 | How does the what-if target get entered and sent? | number input; text field with comma/dot parsing | text field, validated to up to 2 decimals, comma converted to dot, sent as the target query string | Dutch decimal comma input; the API takes the decimal string; a what-if is never saved |
| 2026-11-26 | 06 | What-if target parsing (corrects the earlier task-06 decision) | local comma-to-dot parser \| shared parseDecimalInput | shared parseDecimalInput, then at most 2 decimals | Review 06-r1 B1: one Dutch parser for every UI money field (spec 10 retro item 1); local parser refused 30.000 and 1.234,56 |
| 2026-11-26 | 06 | Run a round-2 review for 11-06 fixes? | skip \| run | skip | Lean checks: fixes prescribed by the review, frontend-only, each pinned by a test; parser reuse is the shared, already-reviewed helper |
| 2026-11-26 | 08 | How does the baseline treat a sale whose gross amount rounded to EUR 0.00 (n16)? | skip it in the sale-history adapter; count it as a zero sale; relax SaleInYear | skip in PortfolioApiSaleHistory | It sold no euros to spread; the domain invariant gross > 0 stays; a Symbol whose only sales are zero-euro simply gets no row. |
| 2026-11-26 | 08 | Exact euros-sold property (n6)? | strict equality; equality within 1e-12 | within the existing 1e-12 tolerance | Strict equality fails on 28-digit division noise (total/3); the tolerance is far below a cent, so no rounding hides a loss. |
| 2026-11-26 | 08 | n5: did tickets 02/05 label totals as covering compared Symbols only? | yes; no, add it | added in BaselinePanel with a test | No-closes row and not-yet month were already tested; the totals label was missing. |
| 2026-11-26 | 07 | How does the Longevity cache key reflect older-history changes (backfill) and stay cheap (n15, n21, S1, S3)? | history_start and len(series) from the full read; a marketdata history version; a new aggregate read of first day, last day and row count per Symbol | New MarketdataApi.price_history_stamps (min day, max day, count per Symbol, one aggregate query); the key holds the joined stamp; the full history is read only on a miss | No history version exists; the aggregate is one cheap query (warm 0.02 s against 0.56 s), and a backfill or dropped days change the count or first day. Additive, no migration. |
| 2026-11-26 | 07 | Which year may the Lifetime snapshot handler refresh (n10)? | any PlanRecalculated year; current year only | Current year only (owner today, from the Clock); the use case returns early otherwise | The projection runs on today's holdings, so another year's target would store a misleading lifetime; a past year's snapshot is kept as stored. Paging test now seeds rows directly. |
| 2026-11-26 | 07 | n11: combined timing of live projection and longevity at the 50,000-path settings maximum | add a test; note only | Note only, no code | The plan page shows longevity (10,000 paths fixed) and the projection is on a separate page with its own path setting; the 0.83 s + 0.3 s sum would matter only if both were ever on one page. Real-store 25 ETFs at 10,000 paths together with the live projection is now timed at about 0.85 s. |
| 2026-11-26 | 07 | How are n4 invariants (months <= horizon, beyond_horizon iff months == horizon) enforced? | in ProjectedLifetime (needs a horizon field); in LongevityResult constructor | LongevityResult.__post_init__ checks both lifetimes; ProjectedLifetime keeps months >= 0 | ProjectedLifetime has no horizon; adding one would change every constructor call. The aggregate-level result has both. |
| 2026-11-26 | 07 | Gate the live projection plus longevity sum on the real store? | gate it; do not gate it | Not gated: only longevity alone (25 ETFs, Max, 10,000 paths x 600 months) and the warm hit are timed on Postgres | The sum measured 0.82-0.86 s alone and 1.007 s under full-suite load (longevity 0.68-0.81 s of it is the full history read on a cold cache); a gate with no margin would flake. The fake-backed sum stays gated. |
| 2026-11-26 | 08 | n9: flag a mid-month first stored close in the baseline? | flag it (new field through domain, API, UI) \| leave unflagged | leave unflagged | A history that starts mid-month makes that month's first stored close a later day than the true first trading day; flagging needs a new domain/API/UI field and a data-coverage signal the spec does not define (02-r1 #3 judged it defensible). The month is priced from the first close we hold; recorded here instead. |
| 2026-11-26 | 08 | n9: Money currency for first closes | hard-coded EUR \| series.currency | series.currency | A non-EUR series is no longer relabelled EUR; the domain refuses it (currently a 500), pinned by a test. |
| 2026-11-26 | 08 | n16 effects of skipping EUR 0.00 sales | skip \| count | skip (restated with effects) | Skipping a EUR 0.00 (dust) sale: first_month is set by real sales only, so a dust sale in an earlier month does not stretch the year's range; the Symbol's shares_sold omits the dust quantity (visible at 6 dp, money moves under a cent); a year whose only sales are EUR 0.00 has no item. Counting would need SaleInYear relaxed and divide by zero for dust-only Symbols. Pinned by tests. Manual needs one line (doc-writer). |
| 2026-11-26 | 09 | n13: avoid rebuilding the baseline chart when toggling chart/table? | keep chart mounted but hidden; leave as is | leave as is | The chart is lazy and ECharts sizes itself on mount; keeping it mounted in a hidden container risks a zero-size render. Remount is cheap (module already loaded), so not worth the risk. |
| 2026-11-26 | 09 | n14: horizon years from API field or formatter? | add horizon_years to API; floor in a frontend formatter | frontend horizonYears floor | Frontend-only task; Math.floor of months/12 cannot print a part year, no backend change. |
| 2026-11-26 | 09 | n18: how to show the new snapshot after a sale? | refetch when plan_pending clears; one follow-up invalidation after a delay | one follow-up invalidation of the snapshots 2s after the sale | plan_pending is not polled, so a single delayed refetch is the simplest fix that needs no new queries. |
| 2026-11-26 | 08 | Run a round-2 review for 11-08 fixes? | skip \| run | skip | Lean checks: fixes prescribed by review 08-r1, tests-heavy, each pinned by a test; no numerics, schema or platform change |
| 2026-11-26 | 07 | Corrected close on an already stored day keeps the history stamp, so a cached longevity result stays stale (review 07-r1 N4) | accept \| add a content checksum to the stamp | accept | Cannot happen in normal running (daily update fetches from last stored day + 1); only via a re-run backfill over stored days or a re-added Symbol; staleness ends on restart or 32-entry eviction |
| 2026-11-26 | 07 | Run a round-2 review for 11-07 fix? | skip \| run | skip | Lean checks: test-only fix prescribed by review 07-r1 B1, verified to fail with the guard removed |
| 2026-11-26 | 07 | Squashed merge round puts docs under the implementer commit (role check) | accept \| split commits | accept | Standing merge-and-squash repair; docs passed the doc-writer check before the squash |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| Spec 11 Grill Decision 6 and plan Contracts say each month withdraws first, then grows, with a EUR 0.01 tolerance, and a not-depleted path reports horizon + 1; ADR 0045 / simulate_gbm grow first, then withdraw, need value >= withdrawal exactly, and report horizon months | docs/specs/11-plan-outcomes.md Grill Decision 6; docs/plans/11-plan-outcomes/plan.md Contracts (simulate_gbm row) | Code and ADRs win; the spec and plan text should be aligned at close so ticket 04 and the manual do not describe the other order | 5 |  |  |
| Close task: align spec 11 Grill Decision 6 and the plan Contract (horizon+1, withdraw-first, 0.01 tolerance) with ADR 0045 (grow then withdraw, exact coverage, months paid capped at the horizon) | docs/plans/11-plan-outcomes/plan.md; docs/specs/11-plan-outcomes.md | 03-r1 | 6 |  |  |
| Close task: fix spec 11 Testing Decisions line 'baseline total proceeds equal the sum of its monthly sales' (contradicts Grill Decision 9); rename test_symbol_b_beats_the_baseline_by_300_euros; tighten the euros-sold property to exact | docs/specs/11-plan-outcomes.md; backend/tests/withdrawal/test_baseline_comparison*.py | 01-r1 #1, #3, #4 | 10 |  |  |
| OWNER DECISION (with spec 07 Box 3 question): baseline uses adjusted closes; past years understated ~1-2%/yr for distributing ETFs and a later split gives a spurious ~+100% difference. Store quoted closes in marketdata and use them for Box 3 and the baseline? | backend/src/app/marketdata; withdrawal baseline; taxation Box 3 | 02-r1 finding 1 | 80 |  |  |
| A non-EUR price series makes GET /withdrawal/baseline return 500 (domain refuses non-EUR close); return an RFC 9457 problem or skip the Symbol with a reason | backend/src/app/withdrawal/adapters/outbound/baseline_inputs.py | 11-08 fix round pinned 500 in a test; spec assumes EUR listings | 20 |  |  |
| Close task: spec 11 Grill Decision 15 says the longevity cache is keyed on the last price date; now the history stamp (first day, last day, row count) | docs/specs/11-plan-outcomes.md | review 11-07 r1 | 2 |  |  |
| history_stamp as a typed tuple instead of str; LongevityProjector protocol into application/ports/; LifetimeSnapshot.restore unused | backend/src/app/withdrawal | review 11-07 r1 nits | 20 |  |  |
| Snapshot refresh after a sale is a fixed 2 s follow-up; poll the snapshot list until the newest snapshot changes (capped); test a new row appears rather than a fetch count; per-year baseline tables still use aria-label | frontend/src/features/withdrawal/useRecordSale.ts; BaselinePanel.tsx:88 | review 11-09 r1 N1, N3, nit | 30 |  |  |
| test_plan_month_alert.py's two month-amount tests fail (expects 9000, gets 12000) when tests/withdrawal runs before tests/daily_chain; pass in default collection order. Reproduces on main. | backend/tests/daily_chain/test_plan_month_alert.py, backend/tests/withdrawal (state leaking across modules) | Order-dependent test isolation; would break a reordered or parallel run | 20 |  |  |
| History stamp formatted as a string in the adapter; cache-key meaning decided outside the application layer; owner_today imported from another use case; LongevityProjector protocol to application/ports | backend/src/app/withdrawal/adapters/outbound/price_history.py:24; refresh_lifetime_snapshot.py | spec 11 cleanup review F3 + nits | 25 |  |  |
