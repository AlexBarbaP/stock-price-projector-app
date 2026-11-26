# 0041. Opt-in catch-up for new subscriptions

- **Status:** accepted
- **Date:** 2026-11-25
- **Amends:** [0022](0022-transactional-outbox-for-domain-events.md)

## Context

ADR 0022 expands an outbox event into deliveries only for the subscriptions that exist when the dispatcher expands it. A subscriber added later never sees older events. The Box 3 projection showed the cost: Taxation (spec 07) subscribed after Portfolio had recorded transactions, so its holding movements missed them and the estimate was wrong. 07-01 review N5 noted the missing "rebuild". Replaying is safe for Taxation because ADR 0039 applies an event only if its event ID is greater than the last one that touched a Transaction, and the inbox stops the same (event, handler) running twice.

## Decision

- **Opt-in flag.** `subscribe(...)` and `subscribe_many(...)` take `catch_up: bool = False` (`Subscription.catch_up`). Only Taxation's four handlers (recorded, edited, deleted, imported) set it. It is opt-in because Notifications handlers must not replay old alerts as new warnings or errors.
- **Gap fill per event.** The first time a dispatcher pass reaches a publisher, one `INSERT ... SELECT` creates a delivery for every outbox event of a catch-up handler's type that has no `outbox_delivery` row for that handler (`NOT EXISTS`, `ON CONFLICT DO NOTHING`), in outbox order. It is two statements per publisher whatever the backlog, atomic, and runs in the background dispatcher task, so start-up is not blocked. Because it works per event and not per handler, a partly filled projection (a handler that got only some events) is repaired too.
- **Safe to replay.** ADR 0039's last-event-ID rule and tombstones make the projection insensitive to order and repeats; the inbox and idempotent handlers guard duplicates. A catch-up handler must stay safe in any order.
- **Dead stays dead.** A delivery that already exists, including a `dead` one, is not touched: only missing rows are filled.
- **No purge.** Catch-up relies on `outbox` and `outbox_delivery` rows never being deleted. A test (`tests/events/test_outbox_retention.py`) fails on any delete or truncate of those tables, and the dispatcher docstring states the reliance. Whoever adds a purge must first make catch-up refuse or report the gap. The inbox is not covered: the dispatcher deletes the inbox rows of failed calls.
- **Drain order.** Filled deliveries are due at once and drain through the normal 100-per-pass collect in outbox order, ahead of newer live events. Other handlers of the same publisher wait about N/100 passes for a backlog of N.

## Consequences

- Closes the "no rebuild" gap from 07-01 review N5. A new or repaired projection fills itself on the next start; no manual replay.
- Cost: one outbox scan per start for each publisher that can carry an opted-in type (see the update below), not one per publisher.
- Existing subscriptions without the flag, such as Notifications, are unaffected.
- Withdrawal (spec 10) should opt in for its projections of Portfolio events.
- A renamed catch-up handler counts as new for the gap fill; the inbox is keyed by handler name, so only handler idempotency protects it.
- Two dispatchers starting together are safe (`ON CONFLICT DO NOTHING`); one may deadlock once and retry on the next pass.

## Update 2026-11-25: catch-up per publisher

The catch-up is no longer one "first pass" step for all publishers. It is tracked per publisher:

- **Only relevant publishers.** A publisher is scanned only if its outbox can hold an opted-in event type: the type starts with `<publisher>.`, or it is `events.EventDeadLettered` (the dispatcher publishes dead letters to any module's outbox). Other publishers are skipped, so the cost above is one scan per relevant publisher.
- **Retry on failure.** A publisher counts as caught up only after its gap fill succeeds. If it fails, the next pass retries that publisher; publishers already finished are not repeated.

The decision is otherwise unchanged.

## Update 2026-11-26: Valuation also opts in

Valuation's `PricesUpdated` subscription (the label board refresh, so Symbols priced before the board existed get a label) also uses `catch_up=True`, not only Taxation's. It now subscribes through `subscribe_many`, and the handler dedupes the batch by Symbol so each Symbol is refreshed once however many events arrive. The decision is otherwise unchanged.

## Update 2026-11-26: Withdrawal also opts in

Withdrawal's four Portfolio transaction subscriptions (`withdrawal.recalculate_on_recorded`, `_edited`, `_deleted`, `_imported`, in `app/withdrawal/adapters/inbound/events.py`) use `catch_up=True`, so a transaction recorded before they existed still reaches the plan. They subscribe through `subscribe_many`: a batch costs one `RecalculatePlan` per handler per dispatcher pass, and the inputs fingerprint (ADR 0052) stores a snapshot only if the plan inputs changed, so replaying history is safe in any order. The `withdrawal.recalculate_on_valuation_settings_changed` subscription is batched too but does not catch up. The decision is otherwise unchanged.

## Update 2026-11-26: bounded fallback after a failed batch

When a batch call (`subscribe_many`) fails, the dispatcher no longer retries every event alone without limit (`_retry_alone`, `BATCH_FALLBACK_FAILURES = 3`, both in `app/platform/events/dispatcher.py`). It now works like this:

- The events are retried alone, one at a time, until 3 of them have failed.
- Then the rest get one batch call.
- If that call fails too, the rest are deferred to the next pass without being charged an attempt (a deferred outcome; their delivery rows keep their `attempts` and `next_attempt_at`, and their inbox rows are removed with the subscriber transaction).

A poison event is still isolated: it is charged and backs off, so the next pass reaches the others. Good events are never dead-lettered unhandled, even when 3 or more poison events sit in one batch. A pass now costs at most 2 batch calls and 3 single calls per batch subscription, instead of 1 + N. Dead letters are still one per delivery. The decision is otherwise unchanged.
