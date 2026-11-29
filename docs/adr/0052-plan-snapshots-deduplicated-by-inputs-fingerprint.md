# 0052. Plan snapshots deduplicated by inputs fingerprint

- **Status:** accepted
- **Date:** 2026-11-26

## Context

Spec 10 (withdrawal plan, ticket 03, Grill Decision 5) wants a plan history: why and when the plan changed. Many things can trigger a recalculation (a sale, a target edit, new valuations), and several can fire for one real change. Storing a snapshot per trigger would fill the history with identical plans. ADR 0018 makes one request one transaction and one command change one aggregate, and ADR 0050 already said that a target or multiplier change would reach the plan through events.

## Decision

**One snapshot per recalculation that changes the plan.** `RecalculatePlan` (`withdrawal.application.recalculate_plan`) loads the Withdrawal year and settings, reads holdings and the year's withdrawals from `PortfolioReader` and the 1-month valuations from `ValuationReader` (adapters over `PortfolioApi` and `ValuationApi`, one call each), runs `plan_withdrawals` and stores a `PlanSnapshot` (`withdrawal.domain.plan_snapshot`) with its `PlanTrigger`. Snapshots are never changed.

**Inputs fingerprint.** `inputs_fingerprint` is a SHA-256 over a canonical JSON of every field of `PlanInputs`: the plan month (`YYYY-MM`, not the day), the Yearly target, the dividends flag, the scaling, the Label thresholds, the withdrawn amounts per month (sales and dividends apart) and, per held ETF sorted by Symbol ID, shares, value, score, label and High target. If it equals the year's latest snapshot's fingerprint, nothing is stored and nothing is published. A later day in the same month with the same inputs gives the same plan, so it gives no new snapshot. A change to the planning algorithm itself does not change the fingerprint; an upgraded rule shows up only when an input moves.

**Triggers (`PlanTrigger`).** `sale-recorded`, `transactions-changed`, `target-changed`, `scaling-changed`, `valuation-settings-changed` (the plan's Contracts) and `first-view`, added by this task: GET `/api/v1/withdrawal/plan` recomputes and stores a snapshot when the year has a target and the latest snapshot is missing or from an earlier plan month (compared with today's Europe/Amsterdam month from the Clock port). Without that, the plan would serve last month's snapshot as the current month after a month change, until spec 12 adds its own month trigger. A query that stores is accepted here because the ticket asks for it. Consumers of `PlanTrigger` (specs 11 and 12) must not match it exhaustively.

**Only the current year.** The plan covers the current Amsterdam Withdrawal year. `RecalculatePlan.execute(trigger, year=...)` returns None for any other year, so a target saved for next year stores no snapshot (first view on 1 January picks it up). A year without a target stores no snapshot.

**Target and scaling saves recalculate through events.** `SetYearlyTarget` and `SetValuationScaling` change one aggregate each and publish `YearlyTargetSet {year}` and `ValuationScalingSet` (both in `withdrawal.application.api`, no amounts) through the outbox in their own unit of work. In-module subscriptions in `withdrawal.adapters.inbound.events` run `RecalculatePlan` with `target-changed` / `scaling-changed` in the dispatcher's transaction. A failed recalculation (a read error from `PortfolioApi` or `ValuationApi`, an invalid value) therefore cannot lose or roll back the owner's save (ADR 0018, no exception needed). Redelivery is harmless twice over: the inbox and the fingerprint. The cost: the new plan appears shortly after the save, not in the same response.

**Event.** A stored snapshot publishes `PlanRecalculated` (`snapshot_id`, `year`, `plan_month`, `trigger`, `current_month_sales` as `PlannedSale`: Symbol ID, shares, limit price) through the outbox in the same unit of work as the snapshot. It carries the current month's Suggested sales so later consumers need no query.

**Withdrawn per month.** Net sale proceeds per month (plus dividends when the flag is on), rounded to cents once. A month whose sells net below zero (fees above proceeds) counts as 0, because `WithdrawnInMonth` requires at least 0 and an odd ledger must not fail the plan. The clamp also applies to dividends.

**Storage.** Migration `0003` (additive, `withdrawal` schema): `plan_snapshot` (index on year and created_at descending), `plan_month`, `plan_sale`, `plan_skip`, in-schema foreign keys only, `lazy="raise"`, loaded with IN-list queries. History is keyset-paginated on (created_at, id), latest first, current year only; earlier years' snapshots are stored; the list serves one year at a time (`year`), and since the 2026-11-29 spec 14 ticket 12 update `GET /plan/history/{snapshot_id}` serves any year's snapshot by id.

## Consequences

- The history shows only real changes, each with its reason.
- Target and multiplier saves stay independent of valuation and portfolio availability; the plan lags the save by one dispatcher run.
- `first-view` is an extra enum value beyond the Contracts, and GET `/plan` may write once per month.
- Spec 12 adds its own month trigger (`PlanMonthStarted`) and `prices-updated`; ticket 04 added the portfolio and valuation event subscriptions that call the same use case: `transactions-changed` now fires on `TransactionRecorded`, `TransactionEdited`, `TransactionDeleted` and `TransactionsImported`, and `valuation-settings-changed` on `ValuationSettingsChanged` (`app/withdrawal/adapters/inbound/events.py`). The transaction triggers carry no current-year filter, since holdings count all years; the fingerprint stores nothing when the inputs are unchanged.
- Leftover: a `year` parameter on the history if earlier years should be reachable.

## Update 2026-11-26 (spec 12 ticket 04, daily recalculation and plan month alert)

- **Trigger `daily`, not `prices-updated`.** Spec 10's Contracts name `prices-updated`. Spec 12 plans every trading day of a catch-up as of that day (Grill Decision 1), so the trigger carries the trading day: `PlanTrigger.DAILY` with the day as the plan's as-of day. Stored and shown as "Daily update".
- **Source `daily` only.** Withdrawal's `ValuationsRecalculated` handler ignores source `settings`: `ValuationSettingsChanged` already recalculates (trigger `valuation-settings-changed`), and the announcement stays daily-only.
- **One snapshot per plan month in a catch-up, not per day.** The inputs fingerprint hashes the plan month, not the day, and the plan reads live holdings and valuations. Days of one month therefore give the same fingerprint and would store nothing. `RecalculateDailyPlan` plans once per distinct plan month of the batch (the month's last day, oldest first) and skips a plan dated before the year's latest snapshot, so a late event never moves the plan backwards. The guard compares the plan date (not the month) and runs inside `RecalculatePlan.execute(not_before_latest=True)` under the year's advisory lock, daily path only; the port method is `latest_plan_date` (was `latest_plan_month`), so a cut-off snapshot from a late same-month event is no longer possible. A catch-up from 28 Nov to 3 Dec stores a November and a December snapshot. Labels stay per day in `valuation`.
- **Alert dedup by two layers.** Withdrawal stores the last announced plan month per year (`plan_month_announcement`, migration `0005`, monotonic upsert, written in the transaction that publishes `PlanMonthStarted`); only a later month announces. Notifications uses dedup key `month:<YYYY-MM>`. A rerun day, a settings rerun or a redelivery finds the month announced; a genuine next month (also December to January) has a new key and a later month, so it is never swallowed. With nothing announced yet the first month is announced, so a target set mid-month gets its alert on the next daily run.
- **Batched lifetime refresh.** `refresh_lifetime_snapshot` runs once per distinct year of a dispatcher pass; the refresh is latest-wins per year, so nothing else changes.
- Intended (task 12-09 review O1): if a user-triggered snapshot is dated after a catch-up's trading day, that day's daily plan is skipped and new valuations wait for the next trigger.

## Update 2026-11-26 (spec 12 ticket 05, limit price alert)

The limit check runs after the daily plan, on the batch's latest day only, and reads that day's adjusted close (Grill Decision 6), not `latest_prices`, which may return a live quote. `LimitPriceReached` is published on every hit day; the alert is deduplicated by notifications key `limit:<symbol>:<YYYY-MM>`, which holds no limit, so a limit that changes within the month does not alert twice (once per Symbol per plan month, user story 17). A re-alert when the limit moves up would need a spec change (a key with the limit or the snapshot ID).

## Update 2026-11-26 (ticket 05, record a sale)

`POST /api/v1/withdrawal/sales` (`record_withdrawal_sale` in `withdrawal.adapters.inbound.http`) runs `RecordSale` (`withdrawal.application.record_sale`), which uses two units of work in sequence. First `SaleRecorder` (`PortfolioApiSaleRecorder` in `withdrawal.adapters.outbound.sale_recorder`) calls `PortfolioApi.record_sell`; the portfolio commits the sell in its own unit of work. Then, best effort and inside a savepoint, `RecalculatePlan.execute(PlanTrigger.SALE_RECORDED)` runs and the current plan is read. If that step fails, the error type is logged, `RecordedSale.plan_pending` is true and the latest stored snapshot is returned; a year with a target and no stored plan answers `ok` with no snapshot and empty months (`no-target` only when the year has no target), and a failing read of the stored plan degrades the same way. Nothing after the recorded sale turns into a 5xx except a lost database connection at the request commit (`DbSession` commits before the response). A refusal by the portfolio (oversell, untracked Symbol, invalid value, concurrent change) is raised as `SaleRefusedError` (`withdrawal.application.errors`) before anything is stored and maps to 422 or 409.

This is the deliberate reading of ADR 0018 for this endpoint: the plan step is not a second aggregate changed by the same command. The sale is the one change, the plan is a derived projection, and a recalculation failure must not undo or hide a recorded sale. The `TransactionRecorded` handler still follows later and recalculates too.

Recalculation is serialised per year: `lock_year` (`withdrawal.adapters.outbound.plan_snapshots`) takes `pg_advisory_xact_lock` on a key naming withdrawal plans and the year, held to the end of the transaction. The request and the `TransactionRecorded` handler therefore do not run at once, and the second sees the first's fingerprint and stores nothing, so one sale yields one snapshot.

## Update 2026-11-29 (spec 14 ticket 07, withdrawal plan API)

Four changes to how recalculation reads and keeps snapshots.

- **Recalculation reads the latest snapshot.** The `PlanSnapshotRepository` port's `latest` replaces `latest_fingerprint`. `RecalculatePlan` loads the year's latest snapshot, compares its fingerprint with the new one, and passes the snapshot to the plan as the previous plan. That gives a past month its stored base, label and multiplier, a changed sale its `previous_shares` ("was N") and a month its Opening amount.
- **A month's Opening amount is kept.** The Opening amount is the amount a month had in the first plan that made it the current month. Later plans of the year copy it from the previous snapshot, also once the month is past. Carried in follows from it: the previous month's Opening amount (current or past) or amount (future) minus what it withdrew and planned. It is stored with the snapshot (migration `0006`), not in the API.
- **`prices_as_of` is outside the fingerprint, with one exception to "snapshots are never changed".** The oldest Latest price as-of among the held ETFs would change on every price update and defeat the deduplication, so it is not hashed. When a recalculation finds unchanged inputs it moves `prices_as_of` forward on the latest snapshot, inside the year lock (`lock_year`), and publishes no event. This is the only change allowed to a stored snapshot: no other field is touched, and an older snapshot is never changed. A plan whose inputs differ still stores a new snapshot.
- **Recorded sales are read live.** A month's recorded sales come from `PortfolioApi.cash_flows(year)` when the plan is shown (the cash flow now carries the price). They are not stored in the snapshot, so an edited or deleted Transaction shows at once, before the recalculation runs.

## Update 2026-11-29 (spec 14 ticket 12, plan history detail)

- **Triggering sale stored on the snapshot.** `RecordSale` passes the sale to `RecalculatePlan.execute(..., sale=...)`, and the snapshot stores it at creation (`PlanSnapshot.sale`, `TriggeringSale`): Symbol ID, shares and price per share. It is written once with the snapshot and never changed, so the "never changed" rule and its single `prices_as_of` exception still hold. The values are rounded as ADR 0004 says (price 4 dp, shares 6 dp), so a stored snapshot can always be loaded. When either rounds to 0 the sale is None and the snapshot has none. It is also None for every other trigger, for snapshots stored before this ticket, and when the `TransactionRecorded` delivery wins the year lock and stores the snapshot first (its trigger is then `transactions-changed`; the request's recalculation sees the same fingerprint and stores nothing).
- **Migration `0007`** (additive, `withdrawal` schema): nullable `sale_symbol_id`, `sale_shares` (18,6) and `sale_price` (14,4) on `plan_snapshot`. Existing rows keep null.
- **One snapshot by id, any year.** `GetPlanSnapshot` (`application/get_plan_history.py`) reads a snapshot by id with its previous snapshot of the same year (`PlanSnapshotReader.find` and `previous`) and returns it with its Plan change (`withdrawal.domain.plan_change`, pure). `GET /api/v1/withdrawal/plan/history/{snapshot_id}` answers it (404 for an unknown id, 422 for a non-UUID). A past snapshot is shown as it was made: no live recorded sales, `prices_stale` null. A history page reads one snapshot more than it shows (the previous of its last entry), so the Plan changes need no read per entry.
- The leftover about reaching earlier years is met by the by-id read and the list's `year` parameter.

## Update 2026-11-29 (cleanup task 14-26, withdrawal tidy)

- **The `prices_as_of` exception lives in the aggregate.** The forward-only rule (never backwards, timezone-aware) is `PlanSnapshot.with_prices_confirmed`; the repository port method is `save_prices_as_of(snapshot)` (it replaces the earlier use-case check). It is still the only change allowed to a stored snapshot.
- **Known race, accepted.** The `TransactionRecorded` handler can still lose the year lock to the request and store the snapshot first (see ticket 12). A strict xfail test now reproduces it. It stays accepted; fixing it means amending this ADR.
- **Pending-sale fallback.** `GetCurrentPlan.of` is public so `RecordSale`'s fallback can return the recorded sales and stale-prices state with the stored plan, best-effort: a failure there returns the bare snapshot, never a 5xx.
