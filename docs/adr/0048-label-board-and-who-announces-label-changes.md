# 0048. Label board and who announces label changes

- **Status:** accepted
- **Date:** 2026-11-26

## Context

The Dashboard labels tile (spec 08 ticket 13) and other modules need each added Symbol's current label cheaply, without running four models per request. Spec 12 will announce label changes (`ValuationLabelChanged`, for Notifications) from its daily recalculation. Spec 08 must therefore store labels now without becoming a second source of announcements. Grill Decisions 15 and 18 of spec 08 cover this; see ADR 0041 (catch-up subscriptions), ADR 0045 (seeding) and ADR 0047 (projection cache).

## Decision

**Board.** The `ValuationLabelBoard` aggregate (`valuation.label_board`, migration `0004`) stores, per added Symbol, the current label and score for the 1-month window at its suggested period, with the last price date. It is refreshed by `RefreshValuationLabels`:

- on `marketdata.PricesUpdated`, for that Symbol; the subscription uses `catch_up=True` so Symbols priced before the board existed get an entry. The handler reads current prices and settings, not the event payload, so replays are idempotent and an unchanged board writes nothing;
- on `valuation.ValuationSettingsChanged`, for every added Symbol (its own outbox, no catch-up needed).

**No events from the board.** Refreshing the board and live projections raise no events. `ValuationLabelChanged` (`symbol_id`, `old_label`, `new_label`, `score`, `last_price_date`) is defined in the published interface but is announced later by spec 12, not by spec 08.

**No score, no entry.** A Symbol with no score (too little data) or no prices has no entry; a stale label would be wrong. So `GET /labels` and `current_labels` do not return a row for every added Symbol, and the Dashboard tile (ticket 13) must not expect one. Consequence for spec 12: its "announced label" would live on this row, and deleting the row on a temporary no-score loses it, so a reappearance looks like a first label (`old_label` empty). Spec 12 may prefer a nullable label to deletion.

**Window valuations skip the projection cache.** `window_valuations` (batch, one price query, no per-Symbol queries) runs the models directly with the same seed, period slice and model order as the live projection, so a board label equals the one the Symbol screen shows at the suggested period. A per-Symbol cache read would repeat one query shape per Symbol (N+1). The cache's `get_many` now rejects keys of mixed Symbols.

**Currency.** Targets are `Money` at 4 dp in the currency read from Marketdata's price series, not assumed.

## Consequences

- The Dashboard and specs 10 and 12 read labels and targets from one place with one price query.
- Every settings change runs all models for all added Symbols in one handler (Monte Carlo included); cost grows with the path count. Moving models off the event loop is a leftover.
- The pipeline (slice, seed, runners, consensus, target source) exists in both `ProjectSymbol` and `window_valuations`; they must stay in step.
- The first dispatch after landing replays older `PricesUpdated` events once (a one-off cost).
- Spec 12 owns announcements and the announced-label field.

## Update 2026-11-26 (spec 12 ticket 02): the announced label has its own table

The announced label does not live on the board row. It lives in `valuation.label_announcement` (migration `valuation` `0005`, one row per Symbol: announced label and the price date it was announced for), so it survives a board drop on a no-score day. A label that returns after a no-score spell is compared with the announced one, not treated as a first label; only the first label ever stored is silent. The row changes only when the announced label changes (an equal label returning does not rewrite it). This supersedes spec 08 Grill Decision 15's "no second label table" for spec 12, and the "Consequence for spec 12" paragraph above. The board itself is unchanged: no score, no entry. The daily recalculation (`DailyPricesUpdated` handler) is the only publisher of `ValuationLabelChanged`; the `PricesUpdated` refresh still updates the board but announces nothing.

## Update 2026-11-26 (spec 12 ticket 03): a settings change reruns the labels

- `ValuationSettingsChanged` no longer refreshes the board silently through `RefreshValuationLabels`. The handler (name `valuation.refresh_labels_on_settings_changed` kept for inbox identity) reruns `RecalculateDailyLabels.rerun` for every Symbol's own latest price date, as `is_latest`. It updates the board, precomputes the projections (ADR 0047), announces label changes against the announced label, and publishes `ValuationsRecalculated` with source `settings`. This replaces spec 08 Grill Decision 15's "publish nothing" for this path. Never-backwards holds: each Symbol uses its own last date and the newer-date check is strict.
- Label-change notifications no longer carry a dedup key. The key `label:<symbol_id>:<price date>` (spec 12 ticket 02), and the `:<old>:<new>` variant tried in this task, swallowed a real change when the owner toggled thresholds A to B to A to B on one price date. Redelivery of one `ValuationLabelChanged` is already idempotent through the notifications inbox and the `source_event_id` unique index, and the event is published only in the transaction that moves the announced label, so each distinct announcement notifies. The `dedup_key` column and its partial unique index stay for other uses.
- Cost: every settings save recomputes all presets for every Symbol. Withdrawal receives `ValuationsRecalculated` (source `settings`) too but ignores it: its `ValuationSettingsChanged` handler already recalculates the plan, so there is no double recalculation (aligned at close).

## Update 2026-11-26 (spec 12 ticket 07): the daily run leaves the refresh to the recalculation

- On a daily run, the `PricesUpdated` refresh skips Symbols that already have a board entry: the daily recalculation (`DailyPricesUpdated`) runs the models once per day and lists every Symbol. Non-daily `PricesUpdated` (backfill, import, symbol added) and Symbols with no entry are still refreshed (ADR 0041 catch-up).
- A Symbol that fails on the latest day is not announced from an older label.
- A Symbol whose last price date is an earlier catch-up day is precomputed at that date.

## Update 2026-11-26 (spec 12 ticket 08): the settings subscription is a batch subscription

The `ValuationSettingsChanged` subscription is now a batch subscription (`subscribe_many`) under the unchanged handler name `valuation.refresh_labels_on_settings_changed` (inbox identity). One dispatcher pass runs one rerun, using the newest settings of the batch, instead of one rerun per event. If the batch fails, the handler falls back to per-event reruns, bounded by the dispatcher's batch fallback (`BATCH_FALLBACK_FAILURES`; the rest wait for the next pass).
