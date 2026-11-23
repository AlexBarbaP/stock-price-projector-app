# 02: Search by name, ticker or ISIN with the EUR rule

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** `SearchSymbols` use case and `GET /symbols/search?q=`: calls `MarketDataProvider.search`, returns at most 20 listings with name, ISIN, exchange, ticker, currency, `can_add`, `reason` when it can't be added, and the existing `symbol_id` when the listing is already tracked (one batched lookup against stored Symbols, no per-result query). The query needs at least 2 characters (422 problem otherwise). The same ETF on two exchanges comes back as two results.

**Blocked by:** 01

**Status:** open

- [ ] Use-case tests with the fake provider: a name, a ticker and an ISIN query each return the listing fields; a non-EUR listing has `can_add: false` and reason "Only EUR listings can be added"; an already-added listing carries its `symbol_id` and `can_add: false`; two exchanges of one ISIN are two results.
- [ ] A provider failure on search is a 503 problem (search has no stored fallback); it never crashes the request.
- [ ] API tests: short query → 422; results shape; the already-added lookup runs one query regardless of result count (N+1 detector).
- [ ] `make codegen` run and the diff committed.
- [ ] Doc-writer: manual entry for searching symbols.
