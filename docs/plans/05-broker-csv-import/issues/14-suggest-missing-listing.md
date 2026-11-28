# 14 Match step suggests the missing listing; one click adds and matches it (owner decision)

Owner decision (2026-11-25, recorded in `.backlog/05/decisions.jsonl`, task 14), amending spec 05 grill decision 11: when an imported product has no tracked Symbol, the app should not send the owner to search by hand. The file already names the listing: ISIN plus the broker's exchange, which the parser maps to a MIC (DEGIRO `XET` -> `XETR`, `EAM` -> `XAMS`). The app finds that listing and offers it with one click. Nothing is added to Symbols without that click, because adding a Symbol also starts its price backfill.

Builds on task 13, which makes the provider's ISIN search return every listing of the fund, including the EUR ones.

## Acceptance criteria

- For a product in state `missing` with a mapped MIC, the app asks Market Data for the listings of its ISIN, through Market Data's published application interface (`app/marketdata/application/api.py`; add a method there, do not import Market Data internals from Portfolio). The **suggestion** is the single listing whose exchange equals the product's MIC and whose currency is EUR.
  - Exactly one such listing: the product carries the suggestion (name, exchange, ticker, currency).
  - None, several, no mapped MIC, or the provider unavailable: no suggestion, the product keeps today's "Search and add symbol" path, with a short reason ("No EUR listing found on <exchange>", "Market data is unavailable right now").
- Provider cost stays bounded: the lookup happens on demand for missing products (for example a per-product suggestion endpoint the Match step calls, or a batch one for all missing products), not on every preview read. No new database schema unless there is no reasonable alternative (if you need one, stop and raise a hard stop).
- Match step (`frontend/src/features/import/MatchStep.tsx`): a missing product with a suggestion shows "Found: <name>, <exchange>, <ticker>, EUR" and an **Add and match** button. **Add all** appears when two or more products have suggestions. Adding uses the existing add-symbol API (`POST /api/v1/symbols` with ISIN, exchange, ticker); the preview is then read again, and the product turns `matched` by the existing rule (exactly one tracked Symbol with that ISIN on that exchange). Errors from the add (409 already added, 422, 502, 503) are shown on that product and leave the others alone. A product without a suggestion looks as today.
- The frontend holds no business logic (it shows the suggestion the API returns and calls the generated client). Run `make codegen` and commit the diff.
- Tests: backend use-case tests with a fake Market Data API (one match, none, several, wrong currency, provider unavailable); an API test for the endpoint; Vitest for the Match step (suggestion shown, Add and match, Add all, an add error on one product). No live network.
- The doc-writer updates `docs/manual/import.md` (Match step) and `docs/manual/import-session.md`, and records the amended matching rule as an ADR.
- `make check` green.
