# 0039. Holding movements are ordered by event ID, deleted ones leave a tombstone

- **Status:** accepted
- **Date:** 2026-11-25

## Context

Taxation needs the shares held on a date to estimate Box 3 tax, without reading the `portfolio` schema. It projects them from Portfolio's transaction events (spec 07). ADR 0022 gives at-least-once delivery with an inbox, which stops the same (event, handler) running twice but does not order events: a retried event can arrive after a later one for the same Transaction, and a late edit must not undo a delete.

## Decision

- **One row per Transaction.** `taxation.holding_movement` holds one Holding movement per buy or sell Transaction: Symbol, trade date, signed `shares_change`, and `last_event_id`. Fees and dividends store nothing.
- **Order by event ID.** A write (one `INSERT ... ON CONFLICT DO UPDATE`, however many movements) applies only when its event ID is greater than the row's `last_event_id`. A redelivered or older event is a no-op. This also makes the projection idempotent without the inbox.
- **Tombstone on delete.** `TransactionDeleted` sets `shares_change` to zero and keeps the row, so a later-arriving older event (or any edit) cannot re-create the movement. Deleting the row would allow that.
- **Edit that is no longer a trade.** The movement is zeroed with `last_event_id` kept, only if a row exists. It is not a tombstone, so a later edit can still bring it back. Portfolio refuses changing a Transaction's type or Symbol today (`refuse_changed_kind`), so this path is unreachable for now.
- **Ordering assumption.** For one Transaction, event ID order is commit order. This holds because event IDs are UUIDv7 minted by one API process, monotonic within it, after the change is serialised by the Symbol advisory lock or the ledger version check. A system clock moved backwards across a restart could mint lower IDs than earlier events, and Taxation would drop a correct newer edit.

## Consequences

- Cheap and N+1-free: one statement per handler call; the read side is one grouped query.
- A second API process, or a clock step across a restart, would need a different order key (a per-Transaction version in the payload).
- Known gap: a non-trade edit or delete with no existing row leaves no ordering marker; unreachable while Portfolio forbids type changes.
- A dead-lettered delivery leaves the projection behind until replayed; that is ADR 0022 behaviour, surfaced through `EventDeadLettered`.
