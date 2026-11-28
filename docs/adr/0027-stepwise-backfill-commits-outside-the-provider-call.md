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

## Update (2026-11-25)

Quote refresh follows the same pattern. `RefreshQuote` asks a `QuoteUnits` port (`application/ports/outbound/quote_units.py`, adapter `SqlQuoteUnits`) for scopes: a read-only scope loads the Symbol views and stored prices, the provider is called with no scope open, and a second scope stores the quote and reads the latest price in one transaction. If the Symbol was removed during the provider call, nothing is written. A non-EUR quote is not stored and the Symbol is flagged stale. The HTTP refresh routes no longer open a request session. Known small window: the second scope checks that the Symbol still exists without taking the Symbol lock, so a removal committing between that check and the write can leave an orphan `quote` row; it is invisible because reads go through the Symbol.

## Update 2026-11-28 (spec 05 ticket 19)

The units-port pattern also covers symbol add, symbol search and import listing suggestions, so none of them holds a database transaction or connection during a provider call. `AddSymbol` uses a `SymbolUnits` port (`marketdata/application/ports/outbound/symbol_units.py`, adapter `adapters/outbound/symbol_units.py`): a scope to check for a duplicate, then the provider call with no scope open, then a second write scope. Because a concurrent add can land between the scopes, `AddSymbol` re-checks for a duplicate inside the write transaction, and the unique constraint stays the backstop. `SearchSymbols` calls the provider first and then reads which results are tracked, through a separate read-only `SymbolReadUnits` port (`marketdata/application/ports/outbound/symbol_read_units.py`, adapter `SqlSymbolReadUnits` in `adapters/outbound/symbol_units.py`). Its scope holds only the `SymbolReader`, with no `SymbolRepository` and no `EventPublisher`, so the query side cannot load an aggregate or publish an event; `AddSymbol` keeps `SymbolUnits`. `SuggestListings` uses a `SuggestUnits` port (`portfolio/application/ports/outbound/suggest_units.py`, adapter `adapters/outbound/suggest_units.py`): a read scope loads the import's missing products (the scope carries a `ProductMatcher`, so its mapping reads stay in that transaction), the provider is called after it closes. The HTTP routes for these no longer hold a request session across the provider call. Tests fail if a transaction is open during a provider call (`backend/tests/support/open_transactions.py`).
