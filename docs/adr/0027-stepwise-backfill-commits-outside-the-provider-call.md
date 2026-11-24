# 0027. A Backfill commits in steps and keeps the provider call outside any transaction

- **Status:** accepted
- **Date:** 2026-11-24

## Context

`BackfillPriceHistory` downloads a Symbol's full Price history from the provider, which can take seconds. The owner should see the `backfilling` state while it runs, and a slow external call must not hold a database transaction open. The owner can also remove the Symbol during the download. See spec 03 and ADR 0022 (outbox).

## Decision

The use case asks a `BackfillUnits` port (`app.marketdata.application.ports.outbound.backfill_units`) for one transaction scope per step. Step 1 loads the Symbol, sets `backfilling` and commits. The provider is then called outside any transaction. Step 2 opens a new scope, reloads the Symbol with a row lock, and either completes it (upsert prices, set `complete`, publish `PricesUpdated`) or fails it (set `failed`, publish `PriceUpdateFailed` with scope `backfill`), all in that one transaction. If the Symbol no longer exists at step 2, nothing is written or published. The price upsert is idempotent, so a repeated or resumed Backfill stores no duplicates.

## Consequences

- `backfilling` is visible during the download; a crash leaves it set, so a later resume must treat `backfilling` like `pending`.
- No transaction spans the provider call; the last write and its event stay atomic through the outbox.
- A Symbol removed mid-download leaves no orphan prices and no events.
- Tests need a fake `BackfillUnits` that records the state committed at each step, not only the final one.
