# The daily chain

After each daily price update the app recalculates everything that depends on prices, then tells you what changed. This page describes the chain end to end and how to follow it in the logs. For the alerts themselves (what each says and when it fires) see [Notifications](notifications.md).

## What runs, in order

1. **Daily price job** (Market Data). At the job time it fetches new prices for every added Symbol. For each trading day it stores, it publishes one `DailyPricesUpdated` event carrying the day, the Symbols updated, whether it is the **latest** day of the run and the job run ID. See [Market data settings](market-data-settings.md).
2. **Valuation**. Recalculates each Symbol's score and label for the day. On the latest day it also compares labels with the last announced ones, precomputes the projection cache for the Symbol screen and the Dashboard (and prunes entries of older price dates), then publishes `ValuationsRecalculated`. See [Valuation](valuation.md).
3. **Withdrawal**. Recalculates the Withdrawal plan, announces a new plan month, and checks the limit prices on the latest day. See [Withdrawal](withdrawal.md).
4. **Notifications**. Turns the label changes, the new plan month and the limit hits into notifications. See [Notifications](notifications.md).

The model calculations run off the main event loop, so the app stays responsive while the chain runs.

Each step runs after the previous one has committed. If a later step fails, the earlier steps' results stay: your labels and plan are current even when an alert is missing.

## Catch-up

If the app was closed for some days, the daily job fetches every missed trading day, oldest first. Each missed day is stored and the app recalculates in order, but the projection precompute and alerts run on the latest day only. A Symbol whose last price is an earlier catch-up day is precomputed at that date, and a Symbol that fails on the latest day raises no label alert from an older label:

- a label that went A, B and back to A during the gap raises nothing; A, B, C raises one change from A to C;
- the new plan month is announced once, naming the latest month, even if the gap crossed several month ends;
- the limit price is checked on the latest day only; an earlier day that closed above the limit raises nothing.

## Known limits

- **A dead-lettered daily price event leaves yesterday's labels.** If the `DailyPricesUpdated` delivery for a day fails five times, the valuation step does not run for it, so the labels stay as the previous day left them until the next daily run. The **Background task failed** notification tells you it happened.
- **A late catch-up day can skip its plan.** The daily plan step reads the year's latest plan snapshot under the year lock. If that snapshot is planned as of a later day than the catch-up day being handled (for example one you triggered yourself), the day is skipped: the newer snapshot is already current, and the plan never moves backwards.

## Reruns and redelivery are safe

Running the job again for a day that is already stored, or delivering an event a second time, changes nothing: labels, cache entries, plan snapshots and notifications stay as they were, and no duplicate notification appears. Each step skips an event it has already handled, and each alert has its own key (the plan month for "New plan month", the Symbol and plan month for "Limit price reached").

## When a step fails

A step that fails is retried with growing waits, up to five attempts. After the fifth the delivery is dead-lettered and a **Background task failed** notification appears (see [Notifications](notifications.md#the-list)). The other steps' results stay committed. A Symbol whose calculation fails inside the valuation step is skipped and reported as an "Unexpected error" notification; the rest of the batch goes on.

## The `chain_step` log line

Each of the three chain steps writes one structured JSON log line named `chain_step` when it finishes successfully. A pass that handles several trading days (a catch-up) writes one line for the whole pass, carrying the newest day. A step that fails writes no `chain_step` line; the dispatcher logs the failure instead.

| Field | Meaning |
| --- | --- |
| `step` | `valuation`, `withdrawal` or `notifications` |
| `correlation_id` | The ID of the daily job run. The same ID is on every step of one run. Empty for a rerun caused by a Valuation settings change. On the notifications step it is the ID from the newest event in the pass that has one, so it is empty only when no event in the pass came from a daily run |
| `duration_ms` | How long the step took, in milliseconds |
| `trading_day` | The newest trading day of the pass (`YYYY-MM-DD`). On the notifications step it is the price date of a label change or limit event and absent for a new plan month |
| `is_latest` | Whether the pass includes the latest day of the run. On the notifications step it is true if any event in the pass comes from a daily job run, and absent otherwise (a pass of settings-rerun events alone, with no `is_latest` and an empty `correlation_id`). The valuation line of a settings rerun carries no `is_latest`, and the withdrawal step writes no line for settings-caused events |
| `source` | `settings` on the valuation line of a settings rerun; absent on daily runs |
| `settings_events` | How many Valuation settings changes the rerun covered (settings rerun only) |
| `trading_days` | How many trading days the pass handled (valuation and withdrawal) |

Counts by step:

- `valuation`: `symbols_recalculated`, `symbols_failed`, `labels_announced`, `cache_entries_written`, `cache_entries_pruned`.
- `withdrawal`: `plans_stored`, `plan_months_announced`, `limit_prices_reached`.
- `notifications`: `event_type`, `events_received`, `notifications_raised`.

A Valuation settings change reruns the labels once per pass, using the newest settings, and logs a `valuation` line with an empty `correlation_id`, `source` `settings`, `settings_events` and the usual valuation counts.

The lines never hold an amount, price or quantity.

### Find one day's lines

Every `chain_step` line of one run has the same `correlation_id`. Find one line of the day (filter on `chain_step` and the `trading_day`), then filter the API container's log on its ID, for example:

```
docker compose logs api | grep '"correlation_id": "<job run id>"'
```

You get the valuation, withdrawal and notifications lines of that run. Adding up their `duration_ms` values shows how long the recalculation took.
